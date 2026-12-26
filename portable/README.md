# Bring just the terminal features you want

The `terminal` bundle puts three **inactive fragments** under `~/.config/dotfiles/`. It does not own `.zshrc` or `.tmux.conf`, install tools, change your Git identity, start a daemon, or load a work profile. The author's existing `zsh` and `tmux` packages stay separate. Do not select those just to get these fragments.

| Package | Files | Effect **after** you source it |
| --- | --- | --- |
| `tmux-style` | [style.tmux](style.tmux) | Top status bar, centered window list, dark colors. Keeps the text of `status-left` and `status-right`. |
| `tmux-keys` | [keys.tmux](keys.tmux) | Use your own prefix with `c`, `-`, `=` for windows and splits, `hjkl` to focus and `HJKL` to resize. Enables extended keys and forwards Shift+Enter as CSI u. |
| `zsh-widgets` | [widgets.zsh](widgets.zsh) | Register a file picker when `fzf` is available and a directory picker when `yazi` is available. No key assignments by default. |

Start with `python3 tools/preview.py terminal`. On a fresh installation use `packages = ["terminal"]` in `.dotter/local.toml`, or select just `packages = ["tmux-style"]`. On an existing installation **append** the desired package to your current selection. [Review the plan before deploying](../docs/sync.md).

## tmux 3.4+

Add only the lines you want to your **own** `~/.tmux.conf`. Put your preferences after the imports. The keys module replaces the listed bindings, including the unprefixed Shift+Enter binding. Skip it if your terminal already handles that key the way you like.

```tmux
source-file -q ~/.config/dotfiles/style.tmux
source-file -q ~/.config/dotfiles/keys.tmux
```

Try a fresh, separate server first: `tmux -L dotfiles-trial -f ~/.config/dotfiles/style.tmux new-session`. This loads only the style. Exit the trial shell when finished. Removing a `source-file` line won't unset bindings in an existing server.

## Zsh

In your **own** interactive `.zshrc`, after plugin setup:

```zsh
if [[ -r ~/.config/dotfiles/widgets.zsh ]]; then
  source ~/.config/dotfiles/widgets.zsh
  (( $+commands[fzf] ))  && bindkey '^G' dotfiles-insert-path
  (( $+commands[yazi] )) && bindkey '^Y' dotfiles-yazi-cd
fi
```

Change or omit either binding to avoid overriding your shortcuts. The file picker inserts one quoted path; the directory picker changes directory without submitting a partially written command. `bat` adds a preview if installed. Open a new shell to test.

To stop following a fragment, remove its import and bindings from your own file, then remove the package from your Dotter selection. Do not edit the linked fragment in place.
