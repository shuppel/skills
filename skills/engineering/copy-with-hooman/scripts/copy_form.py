#!/usr/bin/env python3
"""Ask a human for every UI string at once, and check their words reached the code.

usage: copy_form.py serve  COPY.json [--minutes N]    open the page here, wait, save the answers
       copy_form.py render COPY.json [-o OUT.html]    write the page as one file to send
       copy_form.py accept COPY.json REPLY.json       save answers pasted back from a sent page
       copy_form.py verify COPY.json [--root DIR]     check the answers are in the code

COPY.json is the request, and the answers are saved back into it. SKILL.md has
the format. Exits 2 on a bad file, 1 when no answer came or a string is not in
the code. Python 3.8+, standard library only.
"""

import argparse
import html
import json
import re
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "assets" / "page.html"
MAX_REPLY_BYTES = 1_000_000

# How far apart two halves of a string may sit in the code when a value is
# interpolated between them, as in `Invite {formatCount(people.length)} people`.
MAX_INTERPOLATION = 120


class BadFile(Exception):
    """The request or the reply cannot be used as written."""


def slots_of(request):
    return [slot for screen in request["screens"] for slot in screen["slots"]]


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BadFile(f"{path}: {error}")


def load_request(path):
    request = read_json(path)
    problems = []

    if not isinstance(request, dict) or not request.get("title") or not request.get("screens"):
        raise BadFile(f"{path}: needs a title and at least one screen")

    seen = set()
    for screen in request["screens"]:
        name = screen.get("name") or "unnamed screen"
        if not screen.get("name"):
            problems.append("a screen has no name")
        if not screen.get("slots"):
            problems.append(f"{name}: has no slots")
        screen.setdefault("slots", [])

        ids = set()
        for slot in screen["slots"]:
            slot_id = slot.get("id")
            for key in ("id", "role", "where", "context"):
                if not slot.get(key):
                    problems.append(f"{name}: slot {slot_id or '?'} has no {key}")
            if slot_id in seen:
                problems.append(f"{name}: slot id {slot_id} is used twice")
            seen.add(slot_id)
            ids.add(slot_id)

        previewed = set(re.findall(r"""data-copy=["']([^"']+)["']""", screen.get("preview", "")))
        for slot_id in sorted(previewed - ids):
            problems.append(f"{name}: preview shows {slot_id}, which is not one of its slots")

    if problems:
        raise BadFile("\n".join(f"{path}: {problem}" for problem in problems))
    return request


def save_reply(path, request, reply):
    """Record each answer on its slot. A slot nobody answered stays open."""
    if not isinstance(reply, dict) or not isinstance(reply.get("written"), dict):
        raise BadFile("the reply has no `written` answers")
    written = reply["written"]
    kept = set(reply.get("kept", []))

    slots = slots_of(request)
    unknown = (set(written) | kept) - {slot["id"] for slot in slots}
    if unknown:
        raise BadFile(f"the reply answers slots this request does not have: {', '.join(sorted(unknown))}")

    for slot in slots:
        slot.pop("answer", None)
        slot["status"] = "open"
        if str(written.get(slot["id"], "")).strip():
            slot.update(answer=str(written[slot["id"]]), status="written")
        elif slot["id"] in kept and slot.get("current"):
            slot.update(answer=slot["current"], status="kept")
    request["message"] = reply.get("message", "")

    Path(path).write_text(json.dumps(request, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def print_summary(path, request):
    statuses = [slot["status"] for slot in slots_of(request)]
    counts = ", ".join(f"{statuses.count(status)} {status}" for status in ("written", "kept", "open"))
    print(f"{path}: {counts}")
    if request["message"]:
        print(f"message: {request['message']}")


def render_page(request, served):
    # `<` is escaped so no string in the request can close the script element.
    data = json.dumps({"request": request, "served": served}, ensure_ascii=False).replace("<", "\\u003c")
    page = PAGE.read_text(encoding="utf-8")
    return page.replace("__TITLE__", html.escape(request["title"])).replace("__DATA__", data)


def serve(path, request, minutes):
    # The random path keeps other pages in the same browser from posting answers.
    secret_path = f"/{secrets.token_urlsafe(16)}"
    page = render_page(request, served=True).encode("utf-8")
    answered = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body=b"", content_type="text/plain; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != secret_path:
                return self.respond(404)
            self.respond(200, page, "text/html; charset=utf-8")

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            if self.path != secret_path or length > MAX_REPLY_BYTES:
                return self.respond(404)
            try:
                save_reply(path, request, json.loads(self.rfile.read(length)))
            except (BadFile, ValueError) as error:
                return self.respond(400, str(error).encode("utf-8"))
            self.respond(200)
            answered.set()

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}{secret_path}"
        print(f"waiting for copy at {url}", flush=True)
        webbrowser.open(url)
        answered.wait(minutes * 60)
        server.shutdown()

    if not answered.is_set():
        print(f"no answer after {minutes:g} minutes")
        return 1
    print_summary(path, request)
    return 0


def normalized(source):
    """Undo the escaping and line wrapping that source code adds to a string."""
    source = html.unescape(source)
    source = re.sub(r"\\u\{?([0-9a-fA-F]{4,6})\}?", lambda match: chr(int(match.group(1), 16)), source)
    source = source.replace("\\n", " ").replace("\\", "")
    return re.sub(r"\s+", " ", source)


def is_in_code(slot, root):
    path = root / re.sub(r":\d+$", "", slot["where"])
    if not path.is_file():
        return False

    tokens = [re.escape(token) for token in slot.get("placeholders", {})]
    parts = re.split("|".join(tokens), slot["answer"]) if tokens else [slot["answer"]]
    parts = [normalized(part).strip() for part in parts]
    if not any(parts):
        return False

    # Without the word boundaries, "Save" would be found inside `handleSave`.
    gap = f".{{0,{MAX_INTERPOLATION}}}?"
    pattern = gap.join(re.escape(part) for part in parts)
    before = r"(?<!\w)" if re.match(r"\w", parts[0]) else ""
    after = r"(?!\w)" if re.search(r"\w$", parts[-1]) else ""
    return re.search(before + pattern + after, normalized(path.read_text(encoding="utf-8"))) is not None


def verify(request, root):
    """Print a Markdown table for the pull request, and fail on a missing string."""
    authors = {"written": "human", "kept": "human kept it", "open": "**not written yet**"}
    missing = 0

    print("| String | Where | Copy | Written by | In the code |")
    print("|---|---|---|---|---|")
    for slot in slots_of(request):
        status = slot.get("status", "open")
        found = "-"
        if status != "open":
            found = "yes" if is_in_code(slot, root) else "**no**"
        missing += found == "**no**"

        copy = slot.get("answer", slot.get("current", ""))
        cells = [slot["role"], f"`{slot['where']}`", copy, authors[status], found]
        print("| " + " | ".join(re.sub(r"\s+", " ", cell).replace("|", "\\|") for cell in cells) + " |")

    return 1 if missing else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    serve_command = commands.add_parser("serve")
    serve_command.add_argument("--minutes", type=float, default=60)
    render_command = commands.add_parser("render")
    render_command.add_argument("-o", "--output")
    accept_command = commands.add_parser("accept")
    verify_command = commands.add_parser("verify")
    verify_command.add_argument("--root", type=Path, default=Path("."))
    for command in (serve_command, render_command, accept_command, verify_command):
        command.add_argument("copy")
    accept_command.add_argument("reply")
    args = parser.parse_args()

    try:
        request = load_request(args.copy)

        if args.command == "serve":
            return serve(args.copy, request, args.minutes)

        if args.command == "render":
            output = Path(args.output or Path(args.copy).with_suffix(".html"))
            output.write_text(render_page(request, served=False), encoding="utf-8")
            print(output)
            return 0

        if args.command == "accept":
            save_reply(args.copy, request, read_json(args.reply))
            print_summary(args.copy, request)
            return 0

        return verify(request, args.root)
    except BadFile as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
