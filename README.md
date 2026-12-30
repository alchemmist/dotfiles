<h2><img src="./media/logo.svg" alt="logo" width="82" align="center"> Alchemical dotfiles</h2>
<p align="center"><img src="./media/main-screen.png" alt="main screen" width="650"></p>

Settings for Arch Linux and macOS. Take a palette, follow one config, or keep your own settings on top. **If you already deploy this repo, keep your current `.dotter/local.toml`.** See [how to review updates](docs/sync.md#before-you-pull) before pulling into a live checkout.

## Choose what you follow

| Goal | Start with | What it manages |
| --- | --- | --- |
| Keep my current setup | [Community](.dotter/community.toml) | Five palette files for Alacritty, Kitty and Helix. No entry points. |
| Keep my shell and tmux configs | [Terminal fragments](portable/README.md) | Opt-in Zsh widgets, tmux colors and key bindings. No startup files. |
| Use an app as-is | [Pick packages](docs/sync.md#use-an-app-as-is) | Only the applications you select, including their main configs. |
| Use different settings on each machine | [Layered](.dotter/layered.toml) | Shared terminal files under `upstream.*`; **you** own the main files. |
| Reproduce the author's workstation | [Linux and macOS](docs/sync.md#owner-profiles) | Includes personal Git and SSH configuration. Some profiles install software and register services. |

### Preview without installing

With Git, Python 3.11+ and Dotter 0.13.5, inspect destinations before choosing a profile:

```sh
python3 tools/preview.py --list
python3 tools/preview.py alacritty kitty --compare layered
python3 tools/preview.py linux --compare macos-personal --all
```

[How preview works](docs/sync.md#compare-before-installing) · [Review incoming changes on an existing setup](docs/sync.md#before-you-pull)

### Try the colors

Install Git and [Dotter](https://github.com/SuperCuber/dotter) (tested with 0.13.5). No submodules, package installer or corporate account needed for palettes.

```sh
git clone https://github.com/alchemmist/dotfiles.git
cd dotfiles
cp -n .dotter/community.toml .dotter/local.toml
dotter --dry-run deploy
```

Review the five destinations and [the hooks](.dotter/). If there are conflicts, stop and back up your files. Run `dotter deploy` only after review. [Select a palette in your app](docs/sync.md#use-only-the-palettes) or [compare the two local terminal examples](examples/local/).

> Dotter links files. A Git checkout can change a running app **before** the next deploy. Don't edit through a managed symlink or use `--force` to resolve a conflict.

[Developer field guide](docs/README.md) · architecture, troubleshooting and change recipes

## Checks

After pulling, run [`make check-links`](docs/sync.md#after-syncing-check-helper-links) to catch missing helper scripts before using your hotkeys. This does not deploy or reload anything.

`make test-portable` is the focused suite for both platforms. It needs Git, Python 3.12+, Dotter 0.13.5, Zsh, tmux and the Python dependencies below. It runs with a temporary HOME. It checks package boundaries, imports, keyboard bindings, theme changes and local overrides. No real dotfiles are deployed. CI runs this suite on Apple Silicon and the full suite (including these tests) on Linux.

Use Python 3.12+, Node 24, Git, Bash, Zsh, tmux (3.4+ recommended), FFmpeg with ffprobe, and bc. A missing optional integration can cause skips; read the verbose test report. `make test` uses a temporary HOME. `make test-integration` also runs the migration smoke test and needs lazy-tmux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tests/requirements.txt
make doctor
make test
```

## Components

- [Fast macOS screenshots](docs/screenshots.md) · Flameshot, native picker and lossless PNG clipboard
- [Shell](zsh) · [tmux](tmux) (`prefix` + `I` for GitHub issues) · [Neovim](neovim)
- [Wallpapers](wallpapers) · [browser extensions](browser-extensions)
- [Battery notifications](scripts/battery-check.sh) via the [systemd user timer](systemd/battery-monitor.timer)
- [Goodix fingerprint reader](fingerprint): HONOR MagicBook driver and setup
- [Pi](pi): ensure `github-mcp-server-antex` and `playwright-mcp` are on the PATH inherited by Pi if using those integrations.

[Compatibility and migration notes](CHANGELOG.md)

## Changes to existing workflows

- **Arch and Git:** `make precommit` only scans the index. Use `make snapshot-arch` explicitly to refresh [the consolidated lists](arch/README.md). Check for an old local hook before installing a new one; existing hooks are not automatically replaced.
- **tmux:** install optional plugins explicitly with `./scripts/install-tmux-plugins.sh`. See [plugin and snapshot instructions](tmux/README.md).
- **Calendar:** [authorize from a terminal](scripts/google-calendar.md) rather than from Waybar. Previous working-directory tokens are not imported.
- **Notes:** `python3 scripts/obsidian_rm_note.py --vault PATH NUMBER` previews a change. Review the diff before repeating with `--apply`. Use `--rollback JOURNAL_DIR` with the same vault to restore the saved originals.
- **File export:** from the source directory run `scripts/simlink-copier.sh ../new-export relative/file ...`. No implicit recursive export.
- **Wallpapers:** the selected image is stored under `${XDG_STATE_HOME:-$HOME/.local/state}/wallpapers/`. `./scripts/build-wallpaper-pages.sh --dry-run` lists stale preview candidates without removing them.
