# Sync notes

This log is for people following the configs. Versions are Git revisions, not application releases. Use `git fetch` and [`make updates`](docs/sync.md#before-you-pull) **before** switching revisions: linked configs can reload immediately. Never publish your local config, deploy logs or private cache.

## Next · helper links after a pull

### Stage 1 of the dead-code audit ([#169](https://github.com/alchemmist/dotfiles/issues/169))

Text-only corrections and unused asset removal: no behavior changes. The wallpaper README now names the actual `awww` engine and correct script link (DC-002). Nine unused Wlogout icon variants and blobs were dropped; the logout overlay renders identical images and hover styling (DC-003). The abandoned Neovim/Kitty probe `scripts/test.sh` was retired without any test coverage loss (DC-006). Nightnode help and status no longer promise an unimplemented cluster join or obsolete `NIGHTNODE_MAX_*` override; the failing `join` command and hardware-derived caps are unchanged (DC-015).

The standalone `tmux` package adds two links in `~/scripts`: `tmux-lazy.sh` and `tmux-agent-fork.py`. Full owner profiles already include both via `scripts`. Check for conflicts before deploying. `make check-links` diagnoses missing runtime helpers without changing files. `make updates` now also checks the current links and returns nonzero on missing required helpers.

## Portability checks

`make test-portable` checks both platform profiles in temporary homes. The theme helper uses the shared `tmux-lazy.sh` lookup instead of an absolute Go binary path. It refuses to modify a layered Alacritty entry point without an active Moss import. `wg-domain-list.py` now uses `~/sweet-mist.conf` for the user running it. Do not run it via sudo or against a shared profile.

## [aa2b3f9e](https://github.com/alchemmist/dotfiles/commit/aa2b3f9e) · Linux helper paths

**Linux users:** the Neovim shortcut opens `$HOME/CU` unless `KB_DIR` is set. Figures go to `$HOME/knowledge-base/CU/figures` unless `FIGURES_DIR` is set. Export overrides in the environment inherited by the compositor, not just interactive Zsh. The Waybar helpers honor `XDG_CONFIG_HOME` (default `$HOME/.config`). Use autohide **instead of** an independent Waybar autostart; it no longer reads old PID files or stops externally started bars.

## [6cf37a6](https://github.com/alchemmist/dotfiles/commit/6cf37a6) · opt-in terminal fragments

**Existing installs:** no migration. Your Zsh, tmux and Alacritty entry points are unchanged. The new [terminal fragments](portable/README.md) are inactive until explicitly selected and imported. `terminal` is a new package, not a replacement for `tmux` or `zsh`.

## [15c85b3f](https://github.com/alchemmist/dotfiles/commit/15c85b3f) · preview before installing

**Existing installs:** no migration. Compare planned destinations on Linux and Mac with `python3 tools/preview.py linux --compare macos-personal`. This is not a diff against your real HOME.

## [d080a9eb](https://github.com/alchemmist/dotfiles/commit/d080a9eb) · app packages and local overrides

**Existing installs:** keep your `.dotter/local.toml`. Owner presets retain their prior mappings. New users can select palettes (`community`), individual apps, or [local layers](docs/sync.md#keep-local-differences). `layered` is a preset file, **not** a package. Switching an existing installation needs a backup and a preview because the entry point links move.

## [0f2b83ef](https://github.com/alchemmist/dotfiles/commit/0f2b83ef) · deployment and scripts

**Review before updating:** [Arch snapshots](arch/README.md) are manual; remove old snapshot hooks only after inspecting them. [tmux plugins](tmux/README.md) need an explicit install. [Calendar](scripts/google-calendar.md) requires terminal authorization. Mac owners should review [the work and personal presets](macos/README.md) and back up private agent settings before re-deploying. Changing a Dotter profile does not undo installed software or stop services.
