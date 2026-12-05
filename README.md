# Setpiece Smart Tool

Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard.

This is a [Smart Tool](https://github.com/microsoft/amplifier-smart-tools) which is a library with a thin CLI over it and model-backed capabilities sit behind an interface so many providers can be used.
We support [Amplifier Agent](https://github.com/microsoft/amplifier-agent).

## Installation

Prerequisites:
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- For the model-backed capabilities:
  - `amplifier-agent` agent provider: the model provider's credentials, for instance `OPENAI_API_KEY` for the default `openai/...` models. See [providers](https://github.com/microsoft/amplifier-agent/blob/main/docs/providers.md).
- (Optional) Install the Smart Tools skill so your agent knows about Smart Tools: `npx skills add microsoft/amplifier-smart-tools`

To get started:

```bash
# Install the Agent Skill so your agent knows about it.
npx skills add robotdad/amplifier-smart-tool-setpiece
# Install the tool
uv tool install "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"
# Check the install; needs no credentials
setpiece manifest
```

To use it as a library:

```bash
uv add "setpiece[all] @ git+https://github.com/robotdad/amplifier-smart-tool-setpiece"
```

To update:

```bash
npx skills update setpiece   # add -g for global installs
uv tool upgrade setpiece
```

To uninstall:

```bash
npx skills remove setpiece   # add -g for global installs
uv tool uninstall setpiece
```

## Interface

```bash
# Print the tool's manifest as JSON
setpiece manifest

# Print the models the model-backed capabilities can run on, as JSON
setpiece list-intelligence-models
```

See the [CLI reference](docs/02-cli.md) for every flag and the [library reference](docs/01-library.md) for the Python surface.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for details on how to set up your development environment.
