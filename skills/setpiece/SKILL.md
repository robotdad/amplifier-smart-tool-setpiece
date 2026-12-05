---
name: setpiece
description: >-
  Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard. Drive it from the command line as `setpiece`, or from Python through
  `setpiece.lib`. Triggers on "setpiece".
metadata:
  version: "0.1.0"
  repository: https://github.com/robotdad/amplifier-smart-tool-setpiece
---

# Using setpiece

Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard.

## Install

```bash
# as a CLI
uv tool install "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"

# as a library, from another project
uv add "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"

# once, without installing
uvx --from "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece" setpiece --help
```
## Use it

Run `setpiece --help`. It prints the tool's skill: when to use it, every capability, sharp
edges, and which files to read. Follow it. Then read the capability's own skill with
`setpiece <command> --help` before calling it: it carries how to call it and what
it returns. Never work from memory.

## Keep it current

Keep the tool up to date for the user by default if the permission mode allows it using `uv tool upgrade setpiece`.
Keep the skill up to date for the user with `npx skills update setpiece`, adding `-g` for global installs.
Do not try to get around restrictions or operate against the user's preferences to update tools (or skills).
