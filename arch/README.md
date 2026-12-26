# Arch package snapshots

Run `make snapshot-arch` **on the Arch machine you want to record**, then review
`git diff -- arch` and stage the changes yourself. This replaces both lists. A
failed pacman query (even one with partial output) aborts the snapshot.

- `pacman.txt`: explicitly installed packages from sync databases (`pacman -Qqen`).
- `yay.txt`: explicitly installed foreign packages (`pacman -Qqem`). These may
  include local builds, not just AUR packages. No `yay` command is required.

The initial migration preserved all 425 distinct names from `arch/` and the old
`packages/` lists. Their pacman lists differed by 55 and 33 unique names,
respectively; their foreign lists by 49 each. Names listed as foreign in either
copy went into `yay.txt` only. The old lists did not reliably distinguish
explicit packages from dependencies; review them before restoring. The first
fresh snapshot will reflect the actual install reasons on that host.

## Commit checks

`make precommit` checks the Git index for Yandex OAuth tokens, without updating
packages or staging anything. `make install-precommit` and
`make uninstall-precommit` manage this repository's shared worktree hook only.
Inspect and retire any old snapshot hook manually first. If you have configured
`core.hooksPath`, call `make precommit` from your own hook for this repository.
