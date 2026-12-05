---
smart_tool_format: 1
name: setpiece
version: 0.1.0
description: >-
  Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard
use_cases:
  - >-
    Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard
platforms:
  - linux
  - macos
  - windows
requires:
  - name: amplifier-agent-provider-credentials
    purpose: >-
      The credentials of the model provider the amplifier-agent agent provider calls, for
      instance OPENAI_API_KEY for its default model. Without them, the model-backed
      capabilities cannot run through amplifier-agent.
    optional: true
    install: https://github.com/microsoft/amplifier-agent/blob/main/docs/providers.md

---

Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard.

**The library is the tool.** `setpiece.lib` holds every capability. The CLI is a thin
wrapper over it, so anything you can do from the shell you can also do from Python.

## When to reach for it

- Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard.

## Before writing code

Every capability has its own skill. Read `setpiece <command> --help` before calling it: it
carries how to call it and what it returns. Do not fill gaps from memory. The library source beside this file, `lib.py`, carries the signatures. The
repository's `docs/01-library.md` and `docs/02-cli.md` carry the rest.

## Install

```bash
# as a CLI
uv tool install "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"

# as a library, from another project
uv add "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"

# once, without installing
uvx --from "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece" setpiece --help
```

`[all]` brings the agent provider the model-backed capabilities run through. Drop it for the
deterministic capabilities only.

Verify with `setpiece manifest`, which needs no credentials. To upgrade, run
`uv tool upgrade setpiece`.

## Prerequisites

Deterministic capabilities need only `uv`. Model-backed capabilities run through the
`amplifier-agent` agent provider:

- `amplifier-agent`: [Amplifier Agent](https://github.com/microsoft/amplifier-agent), calling
  the model provider named in the model `<provider>/<model>` with that provider's credentials,
  for instance `OPENAI_API_KEY` for the default `openai/...` models. See its
  [providers](https://github.com/microsoft/amplifier-agent/blob/main/docs/providers.md).

Without one, a model-backed capability fails immediately and names what to configure; it
never falls back to a deterministic answer.

Runs on Linux, macOS, and Windows.

## Straight and smart paths

Deterministic capabilities run with no provider configured. Model-backed capabilities go
through Amplifier Agent, and say so in their help text.

## Output and failure contract

Results go to stdout, diagnostics to stderr. A failure prints a message naming what went
wrong and how to fix it, and exits non-zero: 1 for a failure the tool can name, 2 for a
bad invocation. Never treat an empty result as success.

## Choosing a surface

Import the library from Python. Shell out to the CLI from anything that cannot import
Python in-process: a shell script, a CI job, or an agent that can run commands but not
load a Python object. Both reach the same capabilities.
