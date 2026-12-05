# CLI Reference

The CLI is a thin wrapper over [setpiece.lib](01-library.md). Results go to stdout (`--json` for structured output), diagnostics to stderr. Exit `0` on success, `1` on named failure, `2` on invalid invocation.

## Help and version

```bash
setpiece -V / --version      # print distribution name and installed version
setpiece -h                  # terse command summary
setpiece --help              # full Agent Skill
setpiece <command> -h        # terse option summary for one command
setpiece <command> --help    # capability skill for one command
```

## Deterministic commands (no credentials required)

```bash
setpiece manifest
setpiece list-intelligence-models
setpiece doctor [--json]
setpiece validate-assets <PROJECT> [--require-complete] [--json]
setpiece build <PROJECT> [--output PATH] [--form cinematic|scroll] [--target-bytes INT] [--json]
setpiece pregate <HTML_PATH> [--review-dir PATH] [--form cinematic|scroll] [--fact-sheet PATH] [--target-bytes INT] [--json]
```

## Model-backed commands

```bash
setpiece plan <PROJECT> --form cinematic|scroll [--brief TEXT | --brief-file PATH | --storyboard PATH] \
  [--grounding factual|hybrid|creative] [--narration] [--slice-beats INT] \
  [--agent-provider amplifier-agent] [--model PROVIDER/MODEL] [--review-model PROVIDER/MODEL] [--reasoning-effort LEVEL] [--json]

setpiece realize <PROJECT> [--form cinematic|scroll] [--brief TEXT | --brief-file PATH | --storyboard PATH] \
  [--grounding factual|hybrid|creative] [--narration] [--output PATH] [--target-bytes INT] \
  [--max-revisions INT] [--approved-study] \
  [--agent-provider amplifier-agent] [--model PROVIDER/MODEL] [--review-model PROVIDER/MODEL] [--reasoning-effort LEVEL] [--json]

setpiece review <HTML_PATH> [--review-dir PATH] [--project PATH] \
  [--agent-provider amplifier-agent] [--model PROVIDER/MODEL] [--review-model PROVIDER/MODEL] [--reasoning-effort LEVEL] [--json]

setpiece revise <PROJECT> <DELIVERABLE> [--review-json PATH] [--form cinematic|scroll] [--target-bytes INT] \
  [--agent-provider amplifier-agent] [--model PROVIDER/MODEL] [--review-model PROVIDER/MODEL] [--reasoning-effort LEVEL] [--json]
```
