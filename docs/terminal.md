# Shell, tmux and editors

**Keeping your own startup files?** Follow the [terminal fragments guide](../portable/README.md). The `terminal` bundle installs three inactive imports, not `.zshrc` or `.tmux.conf`. For the full configurations below, review the [package mappings](../.dotter/global.toml) and [deployment guide](sync.md#use-an-app-as-is) first.

## Zsh and Starship

[`.zshrc`](../zsh/.zshrc) sets `EDITOR=nvim`, adds `~/scripts` to `PATH`, and loads Oh My Zsh, Starship, fzf and zoxide when available.

| Shortcut | Action | Requires |
| --- | --- | --- |
| `Ctrl-G` | Insert a quoted file path | fzf; optional bat preview |
| `Ctrl-Y` | Change directory and submit the current line | Yazi |
| `Ctrl-R` | Search command history | fzf shell integration |
| `Ctrl-J` | Pick a visited directory | zoxide and fzf; see limitation below |
| `Ctrl-L` | Clear and redraw the prompt | Zsh |

In the full shell, `zi-widget` declares `local status=$?` after `zi`. `status` is read-only in Zsh, so `Ctrl-J` can fail before prompt reset. This is separate from missing picker dependencies.

The full `Ctrl-Y` widget can execute pending input; the [portable widget](../portable/widgets.zsh) deliberately does not. Review personal aliases before using the full shell: `dot` forces Dotter operations, and `gacp` amends and force-pushes with lease.

[Starship](../starship/starship.toml) reads GitHub PR numbers from a [background cache](../starship/gh-prompt.py) refreshed by Zsh when older than 60 seconds. Missing or stale PR information need not indicate a broken prompt. The `starship` package alone does not install the Zsh refresh hook.

## tmux

The [full configuration](../tmux/.tmux.conf) uses **`Ctrl-a`** as prefix. Use tmux 3.4+.

| After prefix | Action |
| --- | --- |
| `c`, `-`, `=` | New window, top/bottom split, side-by-side split in the pane’s directory |
| `h/j/k/l`, `H/J/K/L` | Focus or resize panes |
| `Enter`, then `v` | Enter copy mode and start selection |
| `i` or `I`, `g` | List GitHub issues or open the repository using `gh` |
| `r`, `R` | Reload configuration or respawn a dead pane |
| `]`, `Shift-T`, `Shift-X` | Park the current pane, reopen most recent, kill permanently |
| `f`, `Ctrl-s` | Pick or save sessions with lazy-tmux |

[Reopen](../scripts/tmux-reopen.py) keeps live panes per session in a detached `undo-*` session. Processes **keep running**, including agents; this session can appear in pickers and lazy-tmux snapshots. Every ten parked panes, tmux shows a reminder. There is no hard limit or automatic cleanup. Closing the last pane parks its window; closing the last window also opens a replacement shell. Undo tries the original layout, falling back to a window if the original disappeared. Only prefix `]` enters this stack, not popup closes, shell exits or kills. The stack is not designed to survive server restarts or session deletion. Run `make check-links` before reloading with prefix `r`.

The `tmux` package includes the [snapshot launcher](../scripts/tmux-lazy.sh) and the agent dispatcher, but not the `lazy-tmux` binary. After a pull, run [make check-links](sync.md#after-syncing-check-helper-links) to catch a missing launcher before trying the picker. The full config starts a one-minute snapshot daemon **including scrollback**. Check `${XDG_STATE_HOME:-$HOME/.local/state}/lazy-tmux/` for launch errors. Copy-mode `y` calls `pbcopy` directly; prefix `y` instead probes installed clipboard utilities.

[Flash and Copycat](../tmux/README.md#optional-plugins) require explicit installation. Reloading does not fetch or build them.

## Editors

- **[Neovim](../neovim)** is a [separate submodule](../.gitmodules). Before deploying `nvim`, run `git submodule update --init --recursive`. The pinned configuration requires Neovim 0.12+, Git and ripgrep. First startup installs plugins; restart afterward. The [diff wrappers](../scripts/nvim_diff.py) use its `ndiff` Lua module: `ndiff` (Zsh alias for `nvimdiv`) opens repository changes; `nvimd` accepts a patch file or piped diff.
- **[Vim](../vim/.vimrc)** is separate from Neovim. The shell alias invokes `/usr/bin/vim -u ~/.vimrc`. Yank mappings use `wl-copy`; swap, backup and persistent undo files are disabled.
- **[Helix](../helix/config.toml)** uses the [nothing theme](../helix/themes/nothing.toml). `H`/`L` switch buffers and `Ctrl-R` reloads the config. Install the [configured language servers](../helix/languages.toml) separately. For just the theme, follow [palette setup](sync.md#use-only-the-palettes).

## Checks

From the repository root, `make test-portable` covers [shell startup](../tests/test_zsh.py), [fragment behavior](../tests/test_terminal_modules.py) and package boundaries. `make test` also exercises [tmux reload and helpers](../tests/test_tmux_config.py), [pane geometry](../tests/test_tmux_resize.py) and [Neovim wrapper arguments](../tests/test_nvim_diff.py). Check skips for optional plugins. The wrapper tests mock Neovim; they do not verify editor startup or language servers.

## Session identity

Prefix `F` passes both pane ID and socket to the [agent dispatcher](../scripts/tmux-agent-fork.py). It inspects the process tree and current command, prefers shallow matches, then delegates to [Pi](../scripts/tmux-pi-fork.py), [Antex](../scripts/tmux-antex-fork.py) or [Codex](../scripts/tmux-codex-fork.py). Don't infer identity from a window title. Preserve pane validation and dry-run forwarding; exercise [Antex](../tests/test_tmux_antex_fork.py) and [Codex](../tests/test_tmux_codex_fork.py) fixtures.

The [Pi binding extension](../pi/extensions/lazy-tmux-pi.ts) requires `TMUX` and `TMUX_PANE`. It checks PID **and start time** for ownership and compares the previous `@lazy_tmux_pi_binding` inside the tmux queue before changing it. Preserve this guard against a stale session clearing another process’s binding.

Forking a pane is not [Mac migration](../migration/tmux-antex/README.md). Backup refreshes a private copy of saved sessions. Treat the whole archive including its manifest as sensitive; verify and rehearse before restore. Use `make test-session-migration` for fixtures, not a real backup.
