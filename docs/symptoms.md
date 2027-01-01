# Find the first useful check

These are implementation and fixture failure paths, not a list of production incidents. Use [isolated tests](development.md#validation-from-the-root) before trying live changes.

| Observation | First useful check | Reference |
| --- | --- | --- |
| Config changed without deploy | Inspect the symlink and imported files. Review incoming paths before the next checkout. | [Live updates](sync.md#before-you-pull) |
| Termux bottom lacks per-core CPU | Use the verified ADB shell rather than granting Termux more privileges. | [oneplus btm](../mobile/oneplus/README.md#per-core-cpu-monitoring) |
| OnePlus status works but Termux SSH times out | Check [cold startup](../mobile/oneplus/README.md#after-reboot) before foregrounding Termux or changing keys. | [SSH recovery](../mobile/oneplus/SKILL.md#termux-ssh-setup-and-recovery) |
| Wrong device on wireless ADB | Check the paired TLS transport and hardware identity. | [Wireless ADB](../mobile/oneplus/README.md#wireless-adb) |
| Phone settings reverted after OTA | Compare the local baseline before restoring one reviewed action. | [OnePlus](../mobile/oneplus/README.md#after-an-update) · [Checks](../mobile/oneplus/SKILL.md) |
| `No default Dotter cache` or `Cannot review update` | First message means no classification snapshot. For the second check fetched ref and cache validity; don't copy another machine’s cache. | [Review logic](../tools/dotfiles-updates.py) |
| `Unexpected Dotter output` or missing new source | Check `dotter --version` (0.13.5) and `git ls-files -- path`. Do not loosen parser checks to accept arbitrary destinations. | [Preview](../tools/preview.py) |
| Terminal fragments installed but inactive | Check that your startup file imports them and later bindings don't replace them. | [Activation](../portable/README.md) |
| `read-only variable: status` after `Ctrl-J` | Check `zi-widget` after `zi`, not just the picker installation. | [Zsh](terminal.md#zsh-and-starship) |
| `undo-*` in session picker or closed agent still running | Prefix `]` parks live panes. Reopen with prefix `Shift-T`, then kill with prefix `Shift-X` if intended. | [tmux](terminal.md#tmux) |
| Picker fails or `lazy-tmux: executable not found` | Run [make check-links](sync.md#after-syncing-check-helper-links) first; a pull alone will not create the new launcher link. If wrapper runs, check PATH and Go bin directories. A daemon lock message is benign only for the exact already-running case. | [Launcher](../scripts/tmux-lazy.sh) |
| `This pane is not running Pi, Antex, or Codex` | Check source pane, socket and process names, not the title. | [Dispatcher](terminal.md#session-identity) |
| `Waybar failed to start or detached` or bar stays visible | Check bar config under `XDG_CONFIG_HOME` and whether another instance owns the bar. Autohide leaves independent bars alone. | [Ownership](../scripts/waybar-autohide.sh) |
| Calendar requests authorization | Distinguish missing/revoked access from no upcoming events via tooltip. Reauthorize only in an interactive terminal. | [Calendar setup](../scripts/google-calendar.md) |
| Mac service still uses old config | Check loaded label versus deployed plist before considering a single-label reload. | [Login services](../macos/README.md#login-services) |
| Screenshot shortcut conflicts or first capture fails | Check macOS shortcut ownership, permissions and renderer cache separately. | [Setup](screenshots.md#setup-and-first-run) |
| `Missing secrets.json for an existing profile` | Stop and restore private backup; do not replace it with an empty file. | [Settings](clients.md#settings-and-secrets) |
| Pi missing KIT rules or browser tools | Check `work`, real checkout markers and `yastore` scope; use `/kit-rules`. Distinguish extension registration, global servers and launch checks. | [Arcadia](clients.md#arcadia-and-kit) |
| `Refusing commit` vs `Could not scan the Git index` | First: remove sensitive content from the index and handle exposure privately. Second: investigate Git scanner failure. Never bypass the hook. | [Scanner](../scripts/reject-yandex-oauth.sh) |
