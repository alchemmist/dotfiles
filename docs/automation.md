# Generated files and external state

## Desktop assets

[Wallpaper generation](../scripts/wallpaper-pages.py) consumes pack images under `wallpapers/*/images/`. Change originals, not pack READMEs or `media/wlp-preview` PNGs. From the root, `./scripts/build-wallpaper-pages.sh --dry-run` reports stale candidates without deleting or rendering; `--list-outputs` returns NUL-separated paths. Neither validates image output. For renderer changes, use [fixtures](../tests/test_wallpaper_pages.py) and compare in a disposable tree with the [workflow’s ImageMagick version](../.github/workflows/gen-wlp-readmes.yaml). Matching PRs build; matching pushes to main can publish generated paths in a separate commit. This is distinct from [runtime wallpaper selection](desktop.md#linux-from-login-to-wayland).

## Waybar and power

[Hypr config](../waybar/hypr-config.json) connects status commands, clicks and refresh signals. Match the module’s signal number when changing `on-click`; a successful toggle need not refresh unrelated modules. Keep stdout machine-readable. [Calendar](../scripts/google-calendar.py) converts events to Waybar JSON; only [interactive authorization](../scripts/google-calendar.md) should start a browser. Its private token is under `XDG_STATE_HOME` (default `~/.local/state`), not Dotter state. Test with [mock data](../tests/test_google_calendar.py).

Do not test [network](../scripts/wireguard-manager.sh) or [shutdown](../scripts/auto_shutdown.sh) by toggling the workstation. [Power and network tests](../tests/test_linux_power_network.py) simulate failing queries, interrupted discharge and cancellation. Keep unknown network state distinct from disabled, and recheck power before shutdown. [Idle poweroff](desktop.md#linux-from-login-to-wayland) is independent of battery policy.

## Notes and publication

- [Note removal](../scripts/obsidian_rm_note.py) plans a numbered change and prints a diff by default. Use `--vault` with a disposable copy. `--apply` writes after displaying the plan, not after a second confirmation. Keep its backup journal for `--rollback DIR`; exercise [rollback tests](../tests/test_obsidian_rm_note.py) before changing renumbering or write order.
- [Public sync](../scripts/sync_public_notes.py) localizes covers, writes blog notes, copies media and generates book pages. `get_metadata_fields` gates note export on public status and `tech_name`; **media copying walks the image tree separately**, not just links from public notes. Book processing also bypasses this gate. Cover localization can rewrite source notes; `generate_book_md_files` removes every top-level `.md` file except `_index.md` in its books output before scanning, and can publish book metadata without `public` or `tech_name`. Isolate generated output and review both input and output trees privately. This is not a read-only preview. Test metadata and stale pages with [temporary fixtures](../tests/test_sync_public_notes.py).

## Video conversion

[mov2mp4](../scripts/mov2mp4.sh) probes streams with ffprobe, defaults to stream copy and converts ProRes to lossless HEVC and selected 16/24-bit PCM formats to ALAC. It omits MOV data tracks including timecode. It encodes in a temporary directory next to the destination and publishes via hard link, not overwrite. Test compatible streams, unsupported output and cleanup using [FFmpeg fixtures](../tests/test_mov2mp4.py); skips without the binaries are not coverage.

## Machine inventory

[Arch snapshots](../arch/README.md) are explicit (`make snapshot-arch`), not a commit hook. [Generator](../scripts/backup-packages.sh) uses pacman even for `yay.txt`; review both outputs before staging. [Tests](../tests/test_arch_precommit.py) inject failures between file replacements. The [fingerprint installer](../fingerprint/README.md), [Mac screensaver](../macos/ascii-eye/README.md) and [browser extension](../browser-extensions/yandex-translate-ad-hider/README.md) have separate installation procedures; don't use them as profile validation.
