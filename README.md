<p align="left">
  <img src="docs/images/setpiece-mark.svg" alt="Setpiece mark" width="64" height="64">
</p>

# Setpiece Smart Tool

Produces self-contained interactive **Cinematic** 3D films and **Scroll** (scrollytelling) web essays for direct end-user viewing from a brief, source bundle, or upstream storyboard.

**[Live Website & Interactive Showcase → https://robotdad.github.io/amplifier-smart-tool-setpiece/](https://robotdad.github.io/amplifier-smart-tool-setpiece/)** — play full unsteered Cinematic 3D & Scroll outputs and side-by-side Sol / Opus / Neon comparisons right in the browser.

This is a [Smart Tool](https://github.com/microsoft/amplifier-smart-tools): a Python library (`setpiece.lib`) with a thin CLI (`setpiece`) over it. Deterministic capabilities run with zero model credentials; model-backed capabilities run through [Amplifier Agent](https://github.com/microsoft/amplifier-agent) (`gemini/gemini-4-neon` default, configurable per run via `<provider>/<model>`).

## Vision and Contracts

- [Vision](docs/00-vision.md)
- [Invocation and Provider Boundary](contracts/invocation.v1.md)
- [Production Study](contracts/production-study.v1.md)
- [Realization and Forms](contracts/realization-and-forms.v1.md)
- [Verification and Independent Review](contracts/verification-and-review.v1.md)

## Installation

Prerequisites:
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Node.js 20+](https://nodejs.org/), `esbuild`, and [Playwright](https://playwright.dev/) with Chromium (for `build` and `pregate`)
- For model-backed capabilities (`plan`, `realize`, `review`, `revise`): model provider credentials for `amplifier-agent`, such as `GOOGLE_API_KEY` / `GEMINI_API_KEY` (default `gemini/gemini-4-neon`), `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY`.

```bash
# Install the Agent Skill
npx skills add robotdad/amplifier-smart-tool-setpiece
# Install Setpiece with amplifier-agent
uv tool install "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"
# Verify local prerequisites (needs no credentials)
setpiece doctor
```

## Quick workflow

```bash
# 1. Produce a Gate 0-2 Production Study (fact sheet, art direction, assets.json, seams, playable slice)
setpiece plan ./my-story --form scroll --brief "Explain how ocean tides shape harbor architecture"

# 2. (Optional) Populate or lock custom assets in ./my-story/assets.json, then validate
setpiece validate-assets ./my-story

# 3. Realize the full standalone HTML deliverable (or one-shot directly with --form and --brief)
setpiece realize ./my-story --approved-study

# 4. Run deterministic GPU-Chromium pre-gate or independent vision review standalone
setpiece pregate ./my-story/my-story.html --json
setpiece review ./my-story/my-story.html --review-model anthropic/claude-opus-5-5 --json
```

See the [library reference](docs/01-library.md) and [CLI reference](docs/02-cli.md) for full signatures and options, and [CONTRIBUTING.md](CONTRIBUTING.md) for development commands.

## Contributing

> [!NOTE]
> This repository is not accepting external contributions or pull requests. Feel free to fork and experiment!

