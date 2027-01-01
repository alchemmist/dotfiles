# From checkout to workstation

Dotter selects files, not a complete runtime. For example `tmux` maps two configs and two helper links without selecting all of `scripts` or installing the lazy-tmux binary. App imports, local overrides and existing services complete the runtime graph. See [terminal consumers](terminal.md).

## Package graph

[global.toml](../.dotter/global.toml) defines packages, dependencies, target types and conditions. The machine selects packages and overrides in `.dotter/local.toml`. A preset file is a starting copy, not a subscription to later changes. [Layered](../.dotter/layered.toml) changes destinations **as well as** selection. Keep [entry points](../examples/local/) outside Dotter in that mode.

| Selection | Effective boundary |
| --- | --- |
| `community` / `terminal` | Palettes / opt-in fragments; no startup files. [Activation](../portable/README.md) is separate. |
| `shared` → `base` | Full app configs, scripts, wallpapers and personal Git **and SSH**. Not a neutral shared profile. |
| `linux` → `desktop-linux` | Base plus Waybar, Zathura and [Wayland desktop](desktop.md); not `default`. |
| [macos-personal](../.dotter/macos-personal.toml) → `desktop-macos` | Base plus Karabiner and Mac files including the [OnePlus bridge](../mobile/oneplus/README.md#mac-bridge); still runs bootstrap. |
| `default` | Base + `work` (pulls `agents`) + `homelab`; no desktop by itself. |
| `macos` | `default` + `desktop-macos`. Conditional targets include work launch services and homelab tools. |

A condition is not a dependency: `homelab` alone doesn't pull `agents`, so its Pi mappings won't activate. Compare [client ownership](clients.md#choose-a-package) before moving a rule.

## Order and failure boundaries

1. [Pre-deploy](../.dotter/pre_deploy.sh) restricts cache permissions, checks skill conflicts for agents, runs Darwin preflight and renders plists for the Mac desktop, then renders agent settings if selected. Conditions see resolved dependencies. The Mac profile is `work` iff the package is present, otherwise `personal`.
2. Dotter maps sources. Symlinks expose edits immediately; templates need rendering. The tracked [template wrappers](../.dotter/templates/) read generated inputs under `.private/macos/launchagents/` and `.private/agent-settings/`: inspect [Mac render](../scripts/deploy-macos.py) and [settings render](../scripts/sync-agent-settings.py) before editing. Never publish rendered private contents.
3. [Post-deploy](../.dotter/post_deploy.sh) tightens regular settings files and reconciles selected skills. [Skill ownership](../.dotter/skills.py) retains unselected entries; dropping `work` does not clean up previously installed skills. Mac apply can install packages and register services; with homelab it checks Nightnode app, plist and source freshness. Work plus either desktop invokes [RTK trust](../scripts/trust-rtk.sh). See [Mac recovery](../macos/README.md#login-services).

Hooks use `set -eu`, not a transaction. A late failure does not roll back earlier links, installs or processes. Identify the failed phase, inspect actual state and [review before retrying or removing links](sync.md#owner-profiles).

## Three different questions

- **What would a fresh selection map?** [Preview](../tools/preview.py) mirrors Git index names as empty fixtures under a temporary HOME. It parses Dotter 0.13.5 output, not app semantics. Stage new files first; no hook execution, secret merge or real destination conflict check.
- **What could a fetched revision change immediately?** [Updates](../tools/dotfiles-updates.py) compares from the merge base and classifies paths against `.dotter/cache.toml`, including descendants of linked directories. Missing cache does not mean safe. [Review the exact commit](sync.md#before-you-pull).
- **What would change on this machine?** Only after trust review, inspect the real local selection and Dotter dry run privately. Check application imports and hook side effects separately. [Regression fixtures](../tests/test_preview.py) cover the preview contract.
