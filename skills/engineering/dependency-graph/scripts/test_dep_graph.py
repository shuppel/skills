"""python3 -m unittest discover -s .claude/skills/dependency-graph/scripts"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("dep_graph.py")

RUST = {
    "Cargo.toml": '[package]\nname = "my-app"\n',
    "src/main.rs": "mod handlers; mod store;\npub struct App;\nfn main() { handlers::run() }\n",
    "src/handlers.rs": "use crate::{store::{self, Row}};\npub fn run() {}\n",
    "src/store.rs": "// use crate::handlers;\nconst S: &str = \"crate::handlers::run\";\npub struct Row;\n"
                    "#[cfg(test)]\nmod tests { use crate::handlers::run; }\n",
}
SCREENS = {
    "web/main.ts": "import {\n  page,\n} from './page.js';\nimport './side.ts';\n",
    "web/page.ts": "import type { T } from './types';\nexport const page = 1;\n",
    "web/side.ts": "// import './main.ts'\nconst late = () => import('./page.ts');\n",
    "web/types.ts": "export type T = 1;\n",
}


def layers(*rows):
    return [{"name": f"row {i}", "files": row} for i, row in enumerate(rows)]


class DepGraph(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.write(RUST | SCREENS)
        self.config = {"name": "app", "graphs": [
            {"name": "server", "roots": ["src/"], "known": [],
             "layers": layers(["src/main.rs"], ["src/handlers.rs"], ["src/store.rs"])},
            {"name": "screens", "roots": ["web/"], "known": [],
             "layers": layers(["web/main.ts"], ["web/page.ts", "web/side.ts"], ["web/types.ts"])}]}
        self.save()

    def write(self, files):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def save(self):
        self.write({"depgraph.json": json.dumps(self.config)})

    def run_script(self, *args):
        done = subprocess.run([sys.executable, SCRIPT, "--repo", self.repo, *args], capture_output=True, text=True)
        self.assertNotIn("Traceback", done.stderr)
        return done.returncode, done.stdout

    def test_comments_strings_and_tests_are_not_imports(self):
        code, said = self.run_script("check")
        self.assertEqual(code, 0, said)
        self.assertIn("server: 3 modules, 2 lines, 0 tangles", said)
        self.assertIn("screens: 4 modules, 4 lines, 0 tangles", said)

    def test_an_import_that_climbs_fails_and_names_its_line(self):
        self.write({"src/store.rs": "\nuse crate::App;\n"})
        code, said = self.run_script("check")
        self.assertEqual(code, 1)
        self.assertIn("src/store.rs -> src/main.rs climbs to a higher layer\n  src/store.rs:2", said)

    def test_a_loop_inside_a_layer_fails(self):
        self.write({"web/page.ts": "import './side.ts';\n"})
        code, said = self.run_script("check")
        self.assertEqual(code, 1)
        self.assertIn("web/page.ts -> web/side.ts closes a loop", said)

    def test_a_known_tangle_passes_until_it_is_fixed(self):
        self.write({"src/store.rs": "use crate::App;\n"})
        self.run_script("baseline")
        self.assertEqual(self.run_script("check")[0], 0)

        self.write({"src/store.rs": ""})
        code, said = self.run_script("check")
        self.assertEqual(code, 1)
        self.assertIn("is untangled", said)

    def test_a_new_file_must_be_given_a_layer(self):
        self.write({"web/extra.ts": ""})
        code, said = self.run_script("check")
        self.assertEqual(code, 1)
        self.assertIn("web/extra.ts has no layer", said)

    def test_a_folder_pattern_makes_one_module(self):
        self.config["graphs"][1]["layers"] = layers(["web/"])
        self.save()
        self.assertIn("screens: 1 modules, 0 lines", self.run_script("check")[1])

    def test_a_drafted_config_passes_its_own_check_and_renders(self):
        (self.repo / "depgraph.json").unlink()
        self.assertEqual(self.run_script("init")[0], 0)
        self.assertEqual(self.run_script("check")[0], 0)
        self.assertEqual(self.run_script("render")[0], 0)
        page = (self.repo / "depgraph.html").read_text()
        self.assertNotIn("__GRAPH__", page)

    def test_a_summary_is_the_opening_of_the_first_comment_that_describes_the_file(self):
        self.write({
            "src/store.rs": "//! F12: keeps `rows`. Reads them\n//! back. Then more.\n//!\n//! Details.\npub struct Row;\n",
            "web/page.ts": "'use client';\n/* eslint-disable */\n/**\n * Draws one page.\n *   /a  a route\n */\n",
        })
        self.assertIn("\nKeeps rows. Reads them back.\n", self.run_script("show", "store")[1])
        self.assertIn("\nDraws one page.\n", self.run_script("show", "page")[1])
        self.assertIn("2 files don't say what they do", self.run_script("check")[1])

    def test_aliases_packages_and_require_resolve(self):
        self.write({
            "app/tsconfig.json": '{\n  // paths\n  "compilerOptions": {"paths": {"@/*": ["./src/*"],}},\n}',
            "app/src/main.ts": "import a from '@/lib/a';\nimport { b } from '@acme/kit';\nimport c from '@acme/kit/c';\n"
                               "const d = require('./d');\nimport React from 'react';\n",
            "app/src/lib/a.ts": "", "app/src/d.js": "",
            "kit/package.json": '{"name": "@acme/kit"}', "kit/src/index.ts": "", "kit/src/c.ts": "",
        })
        self.config["graphs"] = [{"name": "app", "roots": ["app/", "kit/"], "layers": layers(["app/src/main.ts"], ["*"])}]
        self.save()
        self.assertIn("app: 5 modules, 4 lines", self.run_script("check")[1])

    def test_python_imports(self):
        self.write({
            "py/pkg/__init__.py": "",
            "py/pkg/main.py": '"""Runs it."""\nimport logging\nfrom . import store\nfrom .deep.rows import Row\nimport pkg.util as u\n',
            "py/pkg/store.py": "from pkg.util import x, y\ns = 'import pkg.main'\n",
            "py/pkg/util.py": "", "py/pkg/logging.py": "", "py/pkg/deep/__init__.py": "", "py/pkg/deep/rows.py": "",
            "py/test_main.py": "import pkg.main\n",
        })
        self.config["graphs"] = [{"name": "py", "roots": ["py/"], "layers": layers(["py/pkg/main.py"], ["*"])}]
        self.save()
        self.assertIn("py: 7 modules, 4 lines", self.run_script("check")[1])
        self.assertIn("\nRuns it.\n", self.run_script("show", "main")[1])

    def test_brackets_in_a_file_name_are_not_a_pattern(self):
        self.write({"web/[id].ts": ""})
        self.config["graphs"][1]["layers"][2]["files"].append("web/[id].ts")
        self.save()
        self.assertEqual(self.run_script("check")[0], 0)

    def test_show_tells_what_a_change_can_reach(self):
        self.assertIn("a change here can reach 2 modules", self.run_script("show", "store")[1])


if __name__ == "__main__":
    unittest.main()
