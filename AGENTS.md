# Working on dotfiles

Start at [docs/README.md](docs/README.md). Take only the narrowest relevant route. Check constraints and decisions, then verify important behavior in source. Client instructions under `pi/`, `codex/`, `antex/` and `claude/` are deployment inputs, not repository-wide policy.

This checkout may back live symlinks. Review [update safety](docs/sync.md#before-you-pull) before changing revisions. Prefer disposable fixtures; do not deploy, register services or capture private settings as routine tests.

Maintain the wiki as part of implementation, without waiting for a separate request. Correct inaccuracies, record durable discoveries on canonical pages first, preserve history and repair related links. Before completion or commit, review the entire change against the [impact checklist](docs/maintenance.md), update affected pages and indexes in the same logical change and run `make check-docs` plus relevant tests. Work leaving relevant knowledge inaccurate or materially incomplete is unfinished. Avoid churn when nothing durable changed.
