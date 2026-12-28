# Engineering

Skills for working on code, and for keeping an agent honest while it does.

- **[slopgraph](./slopgraph/SKILL.md)**: Audit a repo or pull request for spaghetti code and AI slop. A zero-dependency script ranks structural leads, then Claude reads only the cited lines and tries to refute each one before reporting it. Rust is supported today.
- **[code-like-art](./code-like-art/SKILL.md)**: Review or refine code through four Japanese aesthetic principles: ma, kanso, shibui and mono no aware. Check mode scores and reports, refine mode rewrites while preserving behavior.
- **[eib2m](./eib2m/SKILL.md)**: "Explain It Back To Me." A forced seven-section read-back after (or before) an agent does work, grounded in the actual diff, with a simplest-path check that can return OVERBUILT.
