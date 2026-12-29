# Desktop sessions and automation

These are [owner profiles](sync.md#owner-profiles), not standalone themes. Both include personal Git and SSH settings. Review [package mappings](../.dotter/global.toml) and preview destinations first:

```sh
python3 tools/preview.py linux --compare macos-personal --all
```

## Linux: from login to Wayland

[Zsh](../zsh/.zshrc) on tty1 or tty2 → [wlinitrc](../wlinitrc/wlinitrc) → [fzf compositor picker](../scripts/tdm.sh) → [Hyprland](../hypr/hyprland.conf) or [Sway](../sway/config). Install dependencies separately; review the [Arch lists](../arch/README.md).

- Both compositors run [wayland-session.sh](../scripts/wayland-session.sh), importing the display environment into user systemd before restarting **only an enabled** [Pinglo daemon](../systemd/pinglod.service). Its executable is expected at `~/go/bin/pinglod`.
- Hyprland starts [Waybar](../waybar/hypr-config.json), SwayNC, `awww-daemon`, clipboard history, Hypridle and personal apps. Sway uses [different bar settings](../waybar/sway-config.json) and a solid background. Its example idle commands are commented out.
- **Review [Hypridle](../hypr/hypridle.conf) before login:** dim after 120 seconds, lock after 180, **power off after 1,800**. The [caffeine toggle](../scripts/caffeine-manager.sh) stops the entire idle service, including automatic locking.
- Dotter installs user units but does not enable them. The optional [battery timer](../systemd/battery-monitor.timer) runs [notifications](../scripts/battery-check.sh) every minute; it does not shut down the computer.

Hyprland `Super+W` chooses a [random wallpaper](../scripts/swww_random.sh); `Super+Shift+W` selects a [pack](../scripts/wallpaper_pack_selector.sh). The last successful image is linked at `${XDG_STATE_HOME:-$HOME/.local/state}/wallpapers/current-wallpaper` for [Hyprlock](../hypr/hyprlock.conf). Starting outside `wlinitrc`? Export `XDG_STATE_HOME` before starting the compositor.

## macOS: login services and shortcuts

Follow the [Mac restore guide](../macos/README.md). [Pre-deploy](../.dotter/pre_deploy.sh) checks prerequisites and renders home-specific plists; [post-deploy](../.dotter/post_deploy.sh) invokes [bootstrap](../scripts/bootstrap-macos.zsh). Personal installs missing Homebrew packages and registers Hammerspoon and Syncthing. Work adds Arcadia; homelab adds Nightnode.

[Registration](../scripts/deploy-macos.py) warns rather than restarting an already loaded agent with changed or unknown configuration. Follow the [single-label reload instructions](../macos/README.md#login-services). Nightnode has a separate installer. Undeploy does not reverse these effects.

[Karabiner](../macos/config/karabiner/karabiner.json) remaps Caps Lock to Control and provides desktop switching. [Hammerspoon](../hammerspoon/init.lua) toggles Alacritty with `Option+Return`, handles [screenshots](screenshots.md) with `Cmd+Shift+3`, and loads [window restoration](../hammerspoon/startup-layout.lua). Use the ▦ menu to save or retry a layout. Check macOS permissions and disable the conflicting system screenshot shortcut.

## Shared terminal theme

Hyprland `Super+U` and macOS `Cmd+Shift+U` invoke the [Moss switcher](../scripts/alacritty-theme-toggle.sh). It edits [Alacritty imports](../alacritty/alacritty.toml), records `~/.local/share/nvim/last_theme.txt`, updates running tmux, calls lazy-tmux, requests Neovim’s `pustota` colorscheme and may change Codex to ANSI.

Use the original two-import configuration, not [layered wrappers](sync.md#keep-local-differences). The switcher refuses profiles without an active Moss import. Its in-place Perl edits can replace managed symlinks; inspect links after switching. The [screen-sharing toggle](../scripts/toggle_noscreenshare.sh) explicitly follows symlinks and can modify the checkout.

## Checks

`make test-portable` covers [theme and wrapper behavior](../tests/test_portable_paths.py), [profile boundaries](../tests/test_dotter_profiles.py) and [Mac registration](../tests/test_macos_deploy.py). `make test` adds [wallpapers](../tests/test_desktop_wallpapers.py), [Linux services and power](../tests/test_linux_power_network.py), [bar helpers](../tests/test_linux_helpers.py) and [screenshots](../tests/test_screenshot.py). Separately verify real login, permissions, shortcuts and idle policy.
