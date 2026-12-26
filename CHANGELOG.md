# Sync notes

This log is for people following the configs. Versions are Git revisions, not application releases. Use `git fetch` and [`make updates`](docs/sync.md#before-you-pull) **before** switching revisions: linked configs can reload immediately. Never publish your local config, deploy logs or private cache.

## Next · opt-in terminal fragments

**Existing installs:** no migration. Your Zsh, tmux and Alacritty entry points are unchanged. The new [terminal fragments](portable/README.md) are inactive until explicitly selected and imported. `terminal` is a new package, not a replacement for `tmux` or `zsh`.

## [15c85b3f](https://github.com/alchemmist/dotfiles/commit/15c85b3f) · preview before installing

**Existing installs:** no migration. Compare planned destinations on Linux and Mac with `python3 tools/preview.py linux --compare macos-personal`. This is not a diff against your real HOME.

## [d080a9eb](https://github.com/alchemmist/dotfiles/commit/d080a9eb) · app packages and local overrides

**Existing installs:** keep your `.dotter/local.toml`. Owner presets retain their prior mappings. New users can select palettes (`community`), individual apps, or [local layers](docs/sync.md#keep-local-differences). `layered` is a preset file, **not** a package. Switching an existing installation needs a backup and a preview because the entry point links move.

## [0f2b83ef](https://github.com/alchemmist/dotfiles/commit/0f2b83ef) · deployment and scripts

**Review before updating:** [Arch snapshots](arch/README.md) are manual; remove old snapshot hooks only after inspecting them. [tmux plugins](tmux/README.md) need an explicit install. [Calendar](scripts/google-calendar.md) requires terminal authorization. Mac owners should review [the work and personal presets](macos/README.md) and back up private agent settings before re-deploying. Changing a Dotter profile does not undo installed software or stop services.
