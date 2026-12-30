# Pi

Dotter deploys the reproducible Pi setup into `~/.pi/agent`.

The local Muse entry uses `litellm/muse-turbo` (text only, 131072 total tokens).

Supply `LITELLM_API_KEY` and `ELIZA_API_KEY` privately for the corresponding [providers](models.json). [Global MCP](mcp.json) separately references `GRAFANA_API_TOKEN`, `HOMELAB_WIKI_API_TOKEN` and private token files for Monori and Argo CD. Do not commit credentials.

The package list in `settings.json` is installed by Pi on startup. See [package ownership](../docs/clients.md#choose-a-package) for the `~/code` and `~/code/homelab` project overrides.

[Antex Terminal](themes/antex-terminal.json) uses the terminal palette: foreground accents and code blocks, cyan links and inline code, yellow headings and tool titles.

[MCP gating](../docs/clients.md#arcadia-and-kit) registers servers using checkout markers, not a fixed `~/arcadia` prefix.

## KIT backend-go rules

In a detected checkout’s `yastore` tree, [the extension](extensions/kit-backend-rules.ts) reads sorted Markdown files from `ai/artifacts/rules/kit/backend-go` **in that checkout** before agent start. It removes the prompt section outside that scope. The deployed `rules/` snapshot is not the source read by this loader. Keep per-file path scopes when applying rules.

[Skill paths](kit-backend-rules.json) resolve relative to the detected root. Use `/kit-rules` to check active files and missing resources. Restart Pi after changing startup configuration.
