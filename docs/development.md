# Change recipes

## Validation from the root

Use [test setup](../README.md#checks), not the runtime [script dependencies](../scripts/requirements.txt). [Makefile](../Makefile) is the local command reference. [CI](../.github/workflows/checks.yml) installs a checksum-pinned Dotter 0.13.5. Both runners check the index for a specific OAuth token pattern and require no tracked diff at the end. [Scanner](../scripts/reject-yandex-oauth.sh) is not general secret detection.

Linux has a 15-minute job budget, macOS ARM64 has 45 minutes. If a hosted job has no runner, steps or log, inspect the check annotations for runner capacity errors. Retry the failed job; a longer timeout cannot guarantee runner availability. Do not treat a cancelled check as a successful test run.

| Command | Scope and limits |
| --- | --- |
| `make check-docs` | Offline [wiki checks](maintenance.md) and fixtures. |
| `make check-links` | Read-only check of [linked helper paths](sync.md#after-syncing-check-helper-links) in the current HOME. Also run by `make updates`. |
| `make test-portable` | Requires Dotter, Zsh and tmux; temporary HOME and XDG dirs. Mac CI adds `python3 -m unittest discover -s tests -p test_screenshot.py`. |
| `make doctor && make test` | Linux CI path. [Doctor](../scripts/doctor.py) checks modules and tools, not Dotter. Python discovery runs before Node tests in temporary HOME. Check skips; a Python failure prevents Node execution. |
| `make test-integration` | Adds [migration smoke](../migration/tmux-antex/README.md#development-checks); requires lazy-tmux. |

For one fixture use `python3 -B -m unittest discover -s tests -p test_preview.py`. Unlike `make test`, direct discovery doesn't isolate HOME globally. Inspect setup and stub external commands before running new tests.

## Add a package or change a target

1. Follow [zsh-widgets](../.dotter/global.toml) for an independent fragment. Decide who owns the startup file. Trace consumers and [hook gates](deployment.md#order-and-failure-boundaries); don't add to `base` just to make a helper available.
2. Check local overrides, [examples](../examples/local/) and presets. If introducing a preset, review `PRESETS` and `selection` in [preview](../tools/preview.py). Stage sources and compare both the smallest selection and a bundle with `python3 tools/preview.py terminal --compare linux --all`, substituting affected names.
3. Assert destinations **and absences** in [portable profiles](../tests/test_portable_profiles.py) and [Dotter profiles](../tests/test_dotter_profiles.py). Include pre-existing files and repeated deployment in isolation where appropriate. Run portable tests; update [sync](sync.md), [graph](deployment.md) and names.

## Change a key, helper or theme

Check [full bindings](terminal.md) separately from [opt-in imports](../portable/README.md). Follow [module tests](../tests/test_terminal_modules.py) for ordering, repeat sourcing and user overrides. For a stateful script, model missing binaries, quoting and nonzero exits with PATH stubs like [Linux helpers](../tests/test_linux_helpers.py). For a new Waybar action check [status and refresh](automation.md#waybar-and-power); for a new palette check both app imports and the [switcher](desktop.md#shared-terminal-theme). Run portable then full tests and update the applicable guide and symptoms.

## Change an agent contract

Trace [client ownership](clients.md) first. For captured settings review public JSON, validation in [split_settings](../scripts/sync-agent-settings.py), template and hooks together. Add allowed and rejected cases to [settings tests](../tests/test_agent_settings.py); run `make test-agent-settings`. Don't capture live settings to generate fixtures. For shared PR automation keep both copies of `workflows/pr-babysitter.py` byte-identical ([test](../tests/test_repository.py)). For gated MCP, distinguish Pi from Antex; `make test-arcadia-mcp` tests the [Python gate](../tests/test_arcadia_mcp_gate.py), not Pi extension loading. Update [clients](clients.md) and [Pi notes](../pi/README.md) as applicable.
