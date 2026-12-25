# Arcadia filters (RTK 1.4+)

Dotter links `filters.toml` to the platform RTK directory. Homebrew installs `rtk` via `macos/Brewfile`; on Linux install RTK first (default XDG directory). The Pi extension delegates routing to `rtk rewrite`. No alias is needed.

After editing, run `python3 -m unittest discover -s tests -p test_rtk.py` with Python 3.11+ and redeploy with Dotter. To refresh trust on an existing deployment only, run `sh scripts/trust-rtk.sh` from the repository. This accepts the dotfiles filter hash from an empty directory, not project-local rules. Review changes before deploying.

Check routing with `rtk rewrite -- 'ya make -tt'` (exit 3 is a valid rewrite in Pi). Direct `rtk arc status` runs the filter; `rtk bypass arc status` runs the original. Filters only process stdout; stderr stays separate. Keep raw patches, machine output, interactive tools and search matches out of the filters. Do not rely on filtered output for scripting.
