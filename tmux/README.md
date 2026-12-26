# tmux

Use `Ctrl-a` then `i` (or `I`) for the current repository’s issues and `g`
for the repository in a browser. Both use `gh` in the pane’s directory.

## Picker closes immediately?

`prefix f`, `F11`, `F12` and `prefix Ctrl-s` use `~/scripts/tmux-lazy.sh`.
Git updates the key bindings through a symlink, but **does not create new links**.
Run `make check-links` from your checkout, then `~/scripts/tmux-lazy.sh picker --help`.
If a helper is missing, preview `dotter --dry-run deploy` and review the plan before deploying.
The standalone `tmux` package now includes the launcher and `tmux-agent-fork.py`;
it does not install the external `lazy-tmux` binary. If the binding is already
active, restoring the launcher needs no restart or configuration reload.

## Optional plugins

Run `./scripts/install-tmux-plugins.sh` from the repository, then `Ctrl-a r`.
The installer fetches pinned Flash and Copycat commits into `~/.tmux/plugins`,
applies the local changes and builds Flash. It needs Git, Python 3 and Zig
0.16 or `uv` (which can download Zig). GNU awk is optional for Copycat.
Reloading tmux does not install packages, download releases or rebuild plugins.
The optional status segment uses an existing `~/code/tmux-agent-usage` checkout.

To update, review the revisions and patches together in the installer. Back up
and move aside any previous checkout at a different revision before rerunning;
the installer does not reset local changes or follow branch tips.

## Session snapshots

`scripts/tmux-lazy.sh` looks for `lazy-tmux` on `PATH`, in `$GOPATH/bin`, then
in the Linux and macOS Go bin directories. The daemon writes a private log per
launch under `${XDG_STATE_HOME:-$HOME/.local/state}/lazy-tmux/`. Reloading with
a running daemon leaves the active log alone.

## Resize regression

`python3 -B -m unittest discover -s tests -p test_tmux_resize.py` checks the
final geometry after the reload commands. Set `TMUX_LEGACY_BINARY` to the path
of a tmux build exhibiting the old single-pane bug to test its reproduction
separately. tmux 3.8 already restores the correct height before reload.
