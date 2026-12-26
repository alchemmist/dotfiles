<h2><img src="./media/logo.svg" alt="logo" width="82" align="center"> Alchemical dotfiles</h2>
<p align="center"><img src="./media/main-screen.png" alt="main screen" width="650"></p>

Personal desktop and development settings for Arch Linux and macOS. This repository includes machine-specific software and work integrations. Review the selected Dotter packages and both hooks before deploying; deployment is not a read-only operation.

## Start here

```sh
git clone --recurse-submodules https://github.com/alchemmist/dotfiles.git
cd dotfiles
# Already cloned without Neovim? Run git submodule update --init --recursive
```

Back up existing dotfiles and private settings first. Keep `.private/` outside Git backups and transfer it separately using secure storage. Do not copy a live home directory into the repository. Dotter links many files directly: editing those settings in an application can also edit the checkout. Use `git status --short` before and after deployment.

- **macOS:** follow the [restore guide](macos/README.md) for presets, Homebrew, LaunchAgents and optional corporate access.
- **Arch Linux:** install Git, Dotter, Python 3.12+, Zsh, Oh My Zsh and your chosen desktop and terminal tools. Review the package snapshots rather than blindly installing them. Choose a preset, preview the links and inspect any conflicts before deployment. Do not force replacement of an existing configuration.

```sh
# Arch Linux, from the repository root, for a new installation only
test -e .dotter/local.toml || printf 'packages = ["linux"]\n' > .dotter/local.toml
dotter deploy --dry-run
# Only after review:
dotter deploy
```

To roll back, inspect `dotter undeploy --dry-run` before `dotter undeploy`, then restore your backup. Removing managed links does not undo package installations, running services, generated state or other hook effects. Keep the checkout and `.dotter` cache until you have verified recovery.

## Checks

Use Python 3.12+, Node 24, Git, Bash, Zsh, tmux (3.4+ recommended), FFmpeg with ffprobe, and bc. A missing optional integration can cause skips; read the verbose test report. `make test` uses a temporary HOME. `make test-integration` also runs the migration smoke test and needs lazy-tmux.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tests/requirements.txt
make doctor
make test
```

## Components

- [Shell](zsh) · [tmux](tmux) (`prefix` + `I` for GitHub issues) · [Neovim](neovim)
- [Wallpapers](wallpapers) · [browser extensions](browser-extensions)
- [Battery notifications](scripts/battery-check.sh) via the [systemd user timer](systemd/battery-monitor.timer)
- [Goodix fingerprint reader](fingerprint): HONOR MagicBook driver and setup
- [Pi](pi): ensure `github-mcp-server-antex` and `playwright-mcp` are on the PATH inherited by Pi if using those integrations.

## Changes to existing workflows

- **Arch and Git:** `make precommit` only scans the index. Use `make snapshot-arch` explicitly to refresh [the consolidated lists](arch/README.md). Check for an old local hook before installing a new one; existing hooks are not automatically replaced.
- **tmux:** install optional plugins explicitly with `./scripts/install-tmux-plugins.sh`. See [plugin and snapshot instructions](tmux/README.md).
- **Calendar:** [authorize from a terminal](scripts/google-calendar.md) rather than from Waybar. Previous working-directory tokens are not imported.
- **Notes:** `python3 scripts/obsidian_rm_note.py --vault PATH NUMBER` previews a change. Review the diff before repeating with `--apply`. Use `--rollback JOURNAL_DIR` with the same vault to restore the saved originals.
- **File export:** from the source directory run `scripts/simlink-copier.sh ../new-export relative/file ...`. No implicit recursive export.
- **Wallpapers:** the selected image is stored under `${XDG_STATE_HOME:-$HOME/.local/state}/wallpapers/`. `./scripts/build-wallpaper-pages.sh --dry-run` lists stale preview candidates without removing them.
