# Following these dotfiles

Use one checkout per machine. Each machine has its own ignored `.dotter/local.toml`, deployment cache and local settings. Share **choices**, not the cache, credentials or generated files. The same file can be used as-is on Linux and as an import on macOS.

| File | Who edits it? | Effect of a pull |
| --- | --- | --- |
| Tracked files in the checkout | Upstream, or your fork | Linked files may change immediately. |
| `.dotter/local.toml` | You | Your package selection and path overrides stay local. |
| Local entry points in layered mode | You | Dotter never owns them; imports still follow the checkout. |

**Existing installation?** Don't replace your selection with one of these examples. Dotter treats its package list as the entire desired installation, not an additive operation. Deselecting a package can remove previously managed links. Back up files **and symlink targets** first. Stop if your preview includes unexpected removals. Never use `--force` with a preview.

## Compare before installing

From the clone, run `python3 tools/preview.py` for the community plan, or give one preset or several packages. `--compare` shows what is unique to each selection. Add `--all` to see more than 15 entries per group. No `.dotter/local.toml` is required.

```sh
python3 tools/preview.py --list
python3 tools/preview.py alacritty kitty --compare layered
python3 tools/preview.py linux --compare macos-personal --all
```

For example, the middle command shows that both options share four palettes. Direct mode manages `alacritty.toml` and `kitty.conf`; layered mode manages `upstream.toml` and `upstream.conf` instead.

This is a **destination preview**, not an installation or a test of app behavior. It runs Dotter 0.13.5 in dry-run mode against empty placeholders named from the Git index, with a temporary HOME and cache. No deploy hooks, real template bodies or local selection are copied. The Neovim submodule is represented by its root. File contents, external dependencies, untracked files and effects of running hooks are outside the preview. It cannot detect conflicts with your actual home directory. Still review the real `dotter --dry-run deploy` before applying anything.

## Use only the palettes

Follow the [new install instructions](../README.md#try-the-colors). The `community` preset links five files but does not activate them. Merge the relevant setting into your existing config, avoiding duplicate TOML keys or sections:

| Application | In your own config |
| --- | --- |
| Alacritty | Under `[general]`, append `"~/.config/alacritty/themes/moss-dark.toml"` or `"~/.config/alacritty/themes/moss-light.toml"` to `import`. |
| Kitty | `include ./gruvbox.conf` or `include ./mocha.conf` in `~/.config/kitty/kitty.conf`. |
| Helix | `theme = "nothing"` at the top level of `~/.config/helix/config.toml`. |

## Use an app as-is

On a fresh clone, put the entire selection in `.dotter/local.toml`. Example for a Linux laptop:

```toml
packages = ["alacritty", "helix", "yazi", "zathura"]
```

`dotter --dry-run deploy` shows targets. After review, `dotter deploy` creates links; install the applications and fonts separately. The terminal configs use FiraCode Nerd Font. An app package already includes its themes.

| Packages | Notes |
| --- | --- |
| `alacritty`, `kitty`, `helix`, `yazi`, `vim`, `fastfetch`, `starship`, `wallpapers` | Cross-platform file sets. Review external commands, fonts and tool dependencies. |
| `nvim` | Run `git submodule update --init --recursive` first; this is a separate project. |
| `terminal` or `zsh-widgets`, `tmux-style`, `tmux-keys` | [Three opt-in imports](../portable/README.md). Keeps your existing shell and tmux entry points. |
| `zsh`, `tmux`, `scripts` | Personal startup files and helpers, **not** a generic shell distribution. Inspect aliases, hooks, external commands and `~/scripts` dependencies before opting in. |
| `waybar`, `zathura` | Linux. Waybar modules may need the separate `scripts` package and Linux tools. |
| `karabiner` | macOS. Includes the full keyboard config; installing just this package does not run Homebrew or launchd setup. |
| `git-personal`, `ssh-personal` | Author identity, hosts and URL rewrites. Leave these out on other people's machines. |

## Keep local differences

For example, on a Mac use [`.dotter/layered.toml`](../.dotter/layered.toml) as your **initial** `.dotter/local.toml`. This is a normal Dotter preset, not a second installer:

```toml
packages = ["alacritty", "kitty"]

[files]
"alacritty/alacritty.toml" = "~/.config/alacritty/upstream.toml"
"kitty/kitty.conf" = "~/.config/kitty/upstream.conf"
```

1. Preview and deploy. The main files should **not** be managed. Verify the two `upstream.*` links and their sibling themes before changing an app.
2. In your own regular files, follow [Alacritty](../examples/local/alacritty.toml) and [Kitty](../examples/local/kitty.conf). Merge the imports into existing files; do not copy over a symlink. If you want one app only, remove the other from **both** sections.
3. Set font size, padding or colors locally. Alacritty's main file wins over imports. Leave `keyboard.bindings` unset to inherit the full binding list, including Shift+Enter. Kitty applies later lines last. Don't run the author's theme switcher against these wrappers; it expects the original entry point.

For **mixed** setups, use the same `[files]` trick for only the apps you customize. Example: `packages = ["alacritty", "kitty"]` with only the Kitty mapping leaves Alacritty completely as-is. If an app does **not** support imports, keep a local file and redirect its upstream counterpart to a reference file instead. For example, to follow Helix except for your language servers:

```toml
packages = ["helix"]

[files]
"helix/languages.toml" = "~/.config/helix/languages.upstream.toml"
```

Helix still uses your own `languages.toml`. Compare it with `languages.upstream.toml` when updating. Do not rely on an empty destination to exclude a file expanded from a directory: Dotter 0.13.5 can still link the original path.

### Moving an existing installation to layers

Keep a second working terminal open. Back up the resolved contents of any linked entry points outside the checkout. Add only the desired `[files]` overrides to your current selection. Preview the transition: the old managed main link will be removed and a new `upstream.*` link created. If that is the only expected change, deploy, verify the links and create the local entry points from the examples. Do not edit the old symlinks. Check the new terminal, including padding and Shift+Enter, before closing the original. If you don't need overrides, **no migration is required**.

## Before you pull

A checkout behind a symlink is live. Review the incoming commits **before** changing it:

```sh
git status --short
git fetch origin
make updates                       # Python 3.11+, offline; compares with @{upstream}
git diff HEAD...@{upstream} -- .dotter/ alacritty/ kitty/
```

`make updates` reads the last default Dotter cache and lists incoming paths, not file contents or destination values. It cannot infer transitive imports, untracked links, or the effects of new hooks. No cache? It still shows paths. For a fork, fetch your chosen remote and pass an explicit ref, e.g. `python3 tools/dotfiles-updates.py upstream/main`. Review any local commits separately.

If the tree is clean, the history is fast-forwardable and you approve that **exact revision**, set `REVIEWED_COMMIT` to the full hash from the review command printed by `make updates`:

```sh
git merge --ff-only "${REVIEWED_COMMIT:?set REVIEWED_COMMIT to the reviewed hash first}"
# Only if you use Neovim: git submodule update --init --recursive
dotter --dry-run deploy
```

Review additions, removals, hooks and conflicts before `dotter deploy`. Preview output can contain private values; don't post it verbatim. To evaluate an untrusted change, use a separate clone and disposable environment, not the live checkout. `git pull` followed by a preview is too late for live links.

## After syncing: check helper links

Run `make check-links` after switching revisions, even if Git reports a clean tree. `make updates` also runs the check against the **current** checkout and separately flags incoming scripts outside the last Dotter cache. A new helper will not exist in `~/scripts` just because you pulled its source.

The check reads literal script references from this checkout’s linked tmux, Hammerspoon, Hyprland, Sway, Waybar and battery service configs at their standard paths. It flags missing, broken or non-executable helpers, and reports local overrides without touching them. It does not execute helpers, inspect secrets, infer arbitrary shell expressions, verify external binaries or automatically deploy. Zero linked configs means the check cannot assess your installation. For missing links, review `dotter --dry-run deploy` before applying the intended changes.

## Owner profiles

The existing `shared`, `base`, `default`, `linux`, `macos` and `desktop-macos` selections retain their file mappings. `base` includes personal Git and SSH settings. None is a recommended default for followers.

- **Arch Linux:** clone recursively, review [package lists](../arch/README.md), install the selected apps and shell dependencies. Start a new owner installation with `.dotter/linux.toml`. This adds desktop and systemd user files; inspect startup commands and hardware assumptions.
- **Mac:** see [personal vs full restore](../macos/README.md). `macos-personal.toml` omits corporate setup, **not** system changes. Both profiles now own `~/.local/bin/oneplus`; move any standalone script aside before deployment. The full preset also requires private data and work access.

Never transfer `.dotter/cache*` between machines. Back up `.private/` separately using secure storage. To remove managed links, review `dotter --dry-run undeploy` before `dotter undeploy`. Remove local imports that would point to missing files and restore backups. Undeploy does not uninstall apps or undo running services and hook effects.
