# AI tooling: Pi, Codex, Claude and Antex

These are personal configurations, not portable defaults. Review the [Dotter mappings](../.dotter/global.toml) before selecting a package.

```sh
python3 tools/preview.py agents --compare work --all
python3 tools/preview.py work --compare work homelab --all
```

Preview shows destinations, not credentials, hook effects or conflicts. Follow the [deployment and update guide](sync.md) before applying changes.

## Choose a package

| Package | What it adds |
| --- | --- |
| `agents` | Pi instructions, keybindings and themes; Codex configuration; Antex and Codex hooks and workflows; Claude instructions and notifications; generated settings for all three non-Pi clients. |
| `work` | Includes `agents`. Adds Pi settings, models, extensions, KIT rules and `~/code` MCP override; Antex configuration and Arcadia gate; Claude memory command. |
| `homelab` | With `agents`, adds Pi global MCP configuration, wiki adapter and `~/code/homelab` override. |

The full `macos` preset includes all three. `linux` and `macos-personal` do not. The [skills hook](../.dotter/skills.py) links selected [Codex skills](../codex/skills/) into `~/.agents/skills`; `arc-worktrees` requires `work`. It refuses unmanaged conflicts.

## Review each client

- **[Pi](../pi/README.md)** — `~/.pi/agent`. Review [startup packages](../pi/settings.json), [providers](../pi/models.json) and [MCP servers](../pi/mcp.json). Supply provider keys privately. The [GitHub wrapper](../antex/github-mcp-server-antex) needs authenticated `gh` and a Homebrew server binary; `playwright-mcp` must be on PATH for the global integration.
- **[Codex](../codex/)** — `~/.codex`. Inspect [project trust and MCP configuration](../codex/config.toml), [hooks](../codex/hooks.json) and [instructions](../codex/AGENTS.md).
- **[Claude Code](../claude/)** — `~/.claude`. Review [permissions, hooks and plugins](../claude/settings.public.json). The [notification hook](../claude/hooks/notify.sh) uses Hammerspoon and optionally tmux.
- **[Antex](../antex/)** — `~/.antex`. Review [providers and MCP configuration](../antex/config.toml), [hooks](../antex/hooks.json) and the [Arcadia gate](../antex/arcadia-mcp-gate.py).

**Security:** Both tracked TOML configurations specify `approval_policy = "never"` and `sandbox_mode = "danger-full-access"`. They also contain personal trust decisions and absolute paths. Review these, corporate endpoints and executable hooks before deployment—even `agents` alone includes corporate integrations. Do not edit through managed symlinks.

## Settings and secrets

For Antex, Codex and Claude, the [pre-deploy hook](../.dotter/pre_deploy.sh) merges tracked `settings.public.json` with ignored `.private/agent-settings/<agent>/secrets.json`. Templates deploy the result; the [post-deploy hook](../.dotter/post_deploy.sh) sets live settings to `0600`.

Fresh profiles start with empty private settings. Restore missing secrets for existing profiles from secure backup. After changing application settings, review and capture before redeployment:

```sh
python3 scripts/sync-agent-settings.py capture
```

The [capture script](../scripts/sync-agent-settings.py) rejects unreviewed fields and command changes. Confirm intentional secret removals only after inspecting the reported key names. Keep private backups, authentication stores and session histories outside Git. Pi settings are linked directly, not captured. See [agent restoration notes](../macos/README.md#agent-configuration).

## Arcadia and KIT

Pi [detects checkouts](../pi/extensions/lib/arcadia-context.ts) by `.arcadia.root` and `ya`, not a fixed checkout path. Its [MCP gate](../pi/extensions/arcadia-mcp-gate.ts) adds Kitsql only inside `yastore`; browser servers there require `/kit-browser on`. Use `/kit-rules` to inspect [active rules and missing skills](../pi/extensions/kit-backend-rules.ts). Antex instead validates `arc root` before launching gated servers.

Some paths and helpers are machine-specific. In particular, the [code MCP override](../pi/projects/code/mcp.json) references an external `code-github-mcp-gate.py` not deployed by this repository.

## Checks

From the repository root, with [test dependencies](../README.md#checks) installed:

```sh
make test-agent-settings test-arcadia-mcp test-kit-aisuite
python3 -B -m unittest discover -s tests -p test_dotter_profiles.py
make test
```

The separate [Pi context tests](../pi/tests/arcadia-context.test.ts) include live checkout assumptions and are not part of `make test`.
