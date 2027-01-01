# Find by name

| Entity or alias | Start here | Relevant source |
| --- | --- | --- |
| Dotter, local.toml, base, shared, default, linux, desktop-macos | [Package graph](deployment.md#package-graph) | [Mappings](../.dotter/global.toml) |
| OnePlus, ColorOS, ADB, scrcpy, [btm](../mobile/oneplus/README.md#per-core-cpu-monitoring), [Termux font](../mobile/oneplus/README.md#termux-font) | [Mac bridge](../mobile/oneplus/README.md) | [CLI](../mobile/oneplus/oneplus.py) · [Field notes](../mobile/oneplus/findings.md) |
| community, Moss, Gruvbox, Mocha, nothing | [Palettes](sync.md#use-only-the-palettes) | [Selection](../.dotter/community.toml) |
| layered, upstream.toml, upstream.conf | [Local ownership](sync.md#keep-local-differences) | [Overrides](../.dotter/layered.toml) |
| make check-links, missing helper | [After syncing](sync.md#after-syncing-check-helper-links) | [Checker](../tools/check-links.py) |
| preview, make updates, cache.toml | [State boundaries](deployment.md#three-different-questions) | [Tools](../tools/) |
| terminal, zsh-widgets, tmux-keys, tmux-style | [Import order](../portable/README.md) | [Fragments](../portable/) |
| ZLE, Yazi, fzf, Starship | [Shell](terminal.md#zsh-and-starship) | [Startup](../zsh/.zshrc) |
| lazy-tmux, tmux-reopen, Flash, Copycat, prefix | [Bindings](terminal.md#tmux) | [Config](../tmux/.tmux.conf) |
| agent fork, pane, scrollback | [Session identity](terminal.md#session-identity) | [Dispatcher](../scripts/tmux-agent-fork.py) · [Migration](../migration/tmux-antex/migrate.py) |
| nvim, neovim, ndiff, nvimdiv, Helix | [Editors](terminal.md#editors) | [Diff adapter](../scripts/nvim_diff.py) |
| wlinitrc, Hyprland, Sway, Pinglo, Hypridle, awww/swww | [Wayland startup](desktop.md#linux-from-login-to-wayland) | [Session](../scripts/wayland-session.sh) |
| Waybar, Calendar, XDG_STATE_HOME, caffeine | [Status and power](automation.md#waybar-and-power) | [Modules](../waybar/hypr-config.json) |
| launchd, Hammerspoon, Karabiner, Nightnode, Syncthing | [Mac login](desktop.md#macos-login-services-and-shortcuts) | [Registration](../scripts/deploy-macos.py) |
| Flameshot, AppKit, libpng | [Screenshots](screenshots.md) | [Renderer](../scripts/screenshot-render.c) |
| agents, Claude, Codex, Antex, secrets.json | [Capture and render](clients.md#settings-and-secrets) | [Settings](../scripts/sync-agent-settings.py) |
| Pi, KIT, Kitsql, Arcadia, MCP, work, homelab | [Client gates](clients.md#arcadia-and-kit) | [Context](../pi/extensions/lib/arcadia-context.ts) |
| Stefania, AISuite, antex-import.json | [Work restore](clients.md#work-mac-restore) | [Importer](../scripts/ensure-kit-aisuite.py) |
| mov2mp4, FFmpeg | [Media](automation.md#video-conversion) | [Conversion](../scripts/mov2mp4.sh) |
| RTK, Arc filters | [Trust scope](../rtk/README.md) | [Filters](../rtk/filters.toml) |
| Obsidian, tech_name, book pages | [Publication](automation.md#notes-and-publication) | [Sync](../scripts/sync_public_notes.py) |
| snapshot-arch, yay.txt, pacman | [Inventory](automation.md#machine-inventory) | [Snapshot](../scripts/backup-packages.sh) |
