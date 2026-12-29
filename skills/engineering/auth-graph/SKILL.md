---
name: auth-graph
description: "Draw who can reach what in a codebase, using only roles, gates and policies proven by a line of code, and check that each database is locked for its type, with fixes in plain words. Handles monorepos and microservices. Use for an auth graph, roles map, permissions, RLS or access audit."
---

# Auth graph

The spec graph shows what is planned and the dependency graph shows what the code imports. This one shows who gets in: every app, the databases it uses, and inside each one the roles, the gates they pass, the routes and the data behind them. It then checks the locks that each kind of database has, and says what to fix in words anyone can follow.

One rule keeps it honest: **no line of code, no place on the graph.** Every role, gate and link carries a quote and the file it is in. The script finds that quote again on every run. If the code no longer says it, the item is left out and `check` fails. Never add a role because an app like this usually has one, because a README or a PRD names it, or because the person expects it. If they ask where it is, say the code doesn't have it.

`SKILL_DIR` is the folder holding this file. It needs `scripts/`, `assets/page.html` and `references/databases.md`. If they are missing, only this file was installed: ask the person for the full `auth-graph.skill` and don't rebuild the tool from memory. Python 3.9 or later, nothing else.

## Commands

Run from the repo root, or pass `--repo PATH` before the command.

| Command | What it does |
| - | - |
| `python3 SKILL_DIR/scripts/auth_graph.py scan` | Lists the apps, which databases each one uses, role-like words, guard-like words and routes to read |
| `… init` | Drafts `authgraph.json` with every route it found, none of them read |
| `… check [--json]` | Runs every check. Exits 1 on something open, a route nobody has read, or a claim the code doesn't back |
| `… show admin` | One role, gate, route or table, and what connects to it |
| `… render [-o FILE]` | Writes the page, `authgraph.html` by default |

## Making the graph

1. Run `scan`, and settle the apps and databases first (see the next section). Policies, grants, Firebase rules and the roles they name are read by the script, so leave those out of `authgraph.json`.
2. Run `init`, then fill in what only reading can settle: app roles, the gates in the code, and which gate stands before each route.
3. **Read each file before you quote it.** `scan` gives leads, not facts. A `role` in a chat message is not an access role. A guard that only loads the user may not turn anyone away: follow it to the line that refuses.
4. For each route, find the check that runs on the server. A hidden button or a client-side redirect is not a gate.
5. Add the routes the script can't see, such as GraphQL resolvers, server functions, websockets, queues and cron endpoints. If `scan` finds no routes in an app that has a server, look for how it declares them.
6. Run `check`, fix every claim it can't prove, then `render`.

## Several apps, several databases

An app is a folder with its own manifest, such as `package.json`, `go.mod` or a `Dockerfile`. A folder that others import is shared code, and what it holds counts for every app that uses it. Each database is kept apart: two services can both have an `admin` role or a `users` table, and they stay two things.

An app is linked to a database only by a line of code: its own client library and schema, a shared package it depends on, or a connection address in an env or compose file. Two apps given the same address share one database. When there is only one hosted project or one set of root SQL it could be, the link is drawn dotted, as "probably".

Read the "used by" lines in `scan` and confirm each "probably used by". If something is wrong or unclear, list the apps or databases yourself. A list replaces what the script worked out, so make it complete.

```json
"apps": [{"name": "orders", "path": "services/orders"}],
"databases": [
  {"name": "shop", "type": "postgres", "sql": ["services/orders/db/*.sql"],
   "apps": [{"app": "orders", "at": "services/orders/main.py:3", "quote": "os.environ['SHOP_URL']"}]}
]
```

A route can only use a gate from its own app or from shared code it imports. If a gateway checks the caller for the service behind it, the service itself is still open to anything that can reach it, and the graph says so.

## authgraph.json

```json
{
  "name": "app",
  "skip": ["examples/"],
  "roles": [
    {"id": "admin", "at": "lib/auth.ts:1", "quote": "type Role = 'admin' | 'member'"},
    {"id": "owner", "at": "lib/auth.ts:2", "quote": "owner: ['admin']",
     "inherits": [{"role": "admin", "at": "lib/auth.ts:2", "quote": "owner: ['admin']"}]}
  ],
  "gates": [
    {"id": "requireUser", "allows": ["signed in"], "at": "lib/auth.ts:5", "quote": "function requireUser() {"},
    {"id": "requireAdmin", "allows": ["admin"], "at": "lib/auth.ts:9", "quote": "if (user.role !== 'admin') throw"}
  ],
  "routes": [
    {"id": "DELETE /users/:id", "at": "api/users.ts:12", "quote": "router.delete('/users/:id', requireAdmin,",
     "gates": ["requireAdmin"],
     "touches": [{"table": "users", "at": "api/users.ts:14", "quote": "db.delete(users)"}]},
    {"id": "GET /health", "at": "api/health.ts:3", "quote": "router.get('/health',", "gates": []}
  ],
  "accepted": [{"finding": "app/route: GET /health", "why": "Uptime check"}]
}
```

- `quote` is copied from the file; line breaks and spacing don't matter. The line in `at` only chooses between repeats, so moving code doesn't break anything.
- A role's quote must contain its name. A gate's quote must contain every role it allows, and may run over several lines to reach them.
- `signed in` and `anyone` are levels, not roles. They are always available in `allows`.
- Add `inherits` only if the gates really use that hierarchy. If `requireAdmin` compares with `admin` and nothing else, an owner doesn't pass it.
- A gate named inside the route's own quote is written as a string. Otherwise point at the line that applies it: `{"gate": "requireAdmin", "at": "…", "quote": "router.use(requireAdmin)"}`. That line must name the gate, or be in the file that defines it.
- `gates: []` means you read the route and nothing checks the caller. No `gates` means nobody has read it. Never write `[]` to get past `check`.
- `covers` lets one entry stand for many routes, by address (`"* /admin/*"`) or folder (`"app/api/admin/"`). Use it only when one gate is applied to all of them in one place.
- `touches` ties a route to a table the code creates. It matters most where the app is the only lock. If two of the app's databases have that table, add `"db": "shop"`.
- Roles and gates belong to the folder they are quoted from, so list `admin` once per app that defines it.

**Only the person accepts a finding.** Say what it is and why it might be meant, and wait. `finding` is the text in square brackets in the output of `check`. Never add to `accepted`, or to `skip`, to quiet a failure.

## The locks, by database

The script works out the database from the code and runs the checks that fit it.

| Database | Where its lock is | Checked by the script |
| - | - | - |
| Supabase | Row security, since browsers reach it directly | Row security, wide policies, editable claims, views, owner functions, service key, unseen tables, buckets, edge functions |
| Postgres | Row security if used, otherwise the app | Row security, wide policies, grants to everyone, owner bypass, strong roles, session settings, passwords |
| Firebase | Its rules files | Missing rules, open rules, catch-all rules, test-mode dates |
| MySQL, SQLite, MongoDB | The app: they don't check rows per user | Logins, exposed files, missing login, and every table traced to gated routes |
| Anything else | See its list | By hand |

Read the matching section of [references/databases.md](references/databases.md) every time: it has what the script can't judge, and the full list for databases it doesn't know. Record what you find by hand, with its proof, so it shows on the page:

```json
"findings": [{"title": "The Redis store doesn't ask for a password", "db": "redis", "level": "open",
              "risk": "Anyone who can reach it can read every signed-in session.",
              "fix": "Set a password, and keep it off the internet.", "code": "Set requirepass.",
              "at": "docker-compose.yml:8", "quote": "image: redis:7"}]
```

`level` is `open`, `look` or `locked`. `db` is a database's name or type; leave it out for a finding about an app. Keep `title`, `risk` and `fix` to the wording rules below.

Green means the script found nothing wrong, not that the condition is right. Read every policy's condition yourself, above all the ones that name a role.

## The page

It looks and works like the PRD graph: cards with a color stripe, a breadcrumb, a side panel, search and zoom.

- **Graph** opens on every app and the databases it uses. Opening a card (or double-clicking it) shows who gets in, left to right: Who, Check, Way in, Data. Coral dashed lines reach something with no check in between. A struck-through rule is written but not used. Dashed cards under Who are not roles in the code. A repo with one app and one database opens straight on this view.
- **Who can do what**: each route and table against each role. Filled is everything; outlined is only some of it.
- **What to fix**: every finding in plain words, worst first, with the file, code and exact change folded under "For a developer". The side panel lists what was checked. "Nothing here" is not a pass.

The page lists the app's weak spots and quotes its code. Keep `authgraph.html` out of git, share it privately, and never publish it where others can open it. Show it as a private artifact or attach the file, whichever the session allows.

## Plain words

Assume the reader has never written code. All wording lives in `scripts/words.py`. Follow the same rules in findings you write and in what you say in the chat:

- Say three things: what is wrong, what could happen to real people or their data, and what to do.
- Name the thing and the app it is in. "Anyone on the internet can read everything in invoices", not "RLS disabled on public.invoices".
- Say "may" when the code doesn't settle it. Never make a finding sound worse or surer than it is.
- Leave out terms such as RLS, JWT, policy, scope or middleware. If a developer needs one, put it in `code`, or last, marked as for a developer.

## Reporting

Lead with what to fix, worst first and in plain words, saying which app and database it is in. Give the file and line after it, for a developer. Then say what still needs checking and what couldn't be seen. Name the roles the code really has. Don't recite the graph. Don't change rules or code unless asked. If a secret is in the repo, name the file and never repeat its value.

## Limits

It reads the repo, not the live database. A database that no line of code names can't appear. Changes made in a dashboard don't show, and neither do missing migrations, so say that a clean result is about the code. On Supabase, compare it with the Security Advisor. SQL is replayed in file name order. SQL that a migration builds as it runs is reported, not guessed. A role named in a policy's condition is drawn as allowed, though the condition may ask for more. It doesn't look for injection, weak sessions or broken login flows.
