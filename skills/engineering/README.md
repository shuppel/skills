# Engineering

Skills for working on code, and for keeping an agent honest while it does.

- **[slopgraph](./slopgraph/SKILL.md)**: Audit a repo or pull request for spaghetti code and AI slop. A zero-dependency script ranks structural leads, then Claude reads only the cited lines and tries to refute each one before reporting it. Rust is supported today.
- **[auth-graph](./auth-graph/SKILL.md)**: Draw who can reach what in a codebase: every app, its databases, and the roles, gates and routes inside. Each item must be proven by a quoted line of code. Checks that each database is locked for its type and explains the fixes in plain words. Needs only Python 3.9 or later.
- **[dependency-graph](./dependency-graph/SKILL.md)**: Draw a codebase's real imports as layered cards, with a plain summary of what each file does. One rule keeps it untangled: a module may reach down or sideways, never up, and never in a circle. A check fails on any new tangle. Reads Rust, TypeScript, JavaScript and Python.
- **[code-like-art](./code-like-art/SKILL.md)**: Review or refine code through four Japanese aesthetic principles: ma, kanso, shibui and mono no aware. Check mode scores and reports, refine mode rewrites while preserving behavior.
- **[eib2m](./eib2m/SKILL.md)**: "Explain It Back To Me." A forced seven-section read-back after (or before) an agent does work, grounded in the actual diff, with a simplest-path check that can return OVERBUILT.
