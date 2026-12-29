# Pi

Dotter deploys the reproducible Pi setup into `~/.pi/agent`.

The tracked configuration contains no credentials. Set these environment variables in the private shell environment when using custom providers:

- `LITELLM_API_KEY`
- `CURSOR_API_KEY`
- `ELIZA_API_KEY`
- `GRAFANA_API_TOKEN`
- `HOMELAB_WIKI_API_TOKEN`

The package list in `settings.json` is installed by Pi on startup. See [package ownership](../docs/clients.md#choose-a-package) for the `~/code` and `~/code/homelab` project overrides.

`themes/antex-terminal.json` keeps the terminal ANSI palette while using Antex-like semantic roles: green accents, yellow model/tool emphasis, cyan links, and magenta code/stash accents.

[MCP gating](../docs/clients.md#arcadia-and-kit) uses checkout markers, not a fixed `~/arcadia` prefix.

## KIT backend-go rules

In a detected checkout’s `yastore` tree, [the extension](extensions/kit-backend-rules.ts) reads sorted Markdown files from `ai/artifacts/rules/kit/backend-go` **in that checkout** before agent start. It removes the prompt section outside that scope. The deployed `rules/` snapshot is not the source read by this loader. Keep per-file path scopes when applying rules.

[Skill paths](kit-backend-rules.json) resolve relative to the detected root. Use `/kit-rules` to check active files and missing resources. Restart Pi after changing startup configuration.
