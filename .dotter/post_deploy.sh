#!/bin/sh
set -eu

if [ '{{#if dotter.packages.agents}}yes{{/if}}' = yes ]; then
    for agent in antex codex claude; do
        settings="$HOME/.$agent/settings.json"
        if [ -f "$settings" ] && [ ! -L "$settings" ]; then
            chmod 600 "$settings"
        fi
    done
    python3 .dotter/skills.py {{#if dotter.packages.work}}--work{{/if}}
fi

if [ '{{#if dotter.packages.desktop-macos}}yes{{/if}}' = yes ]; then
    [ "$(uname -s)" = Darwin ] || exit 1
    profile='{{#if dotter.packages.work}}work{{else}}personal{{/if}}'
    /bin/zsh -f scripts/bootstrap-macos.zsh "$profile" apply
    if [ '{{#if dotter.packages.homelab}}yes{{/if}}' = yes ]; then
        app="$HOME/Applications/SocratNight.app/Contents/MacOS/SocratNight"
        plist="$HOME/Library/LaunchAgents/org.alchemmist.socrat-night.plist"
        # The installer restarts its agent. Avoid rebuilding an unchanged app.
        if [ ! -x "$app" ] || [ ! -f "$plist" ] || [ macos/nightnode/menubar.swift -nt "$app" ] ||
            [ macos/nightnode/install-macos.zsh -nt "$app" ]; then
            /bin/zsh -f macos/nightnode/install-macos.zsh
        fi
    fi
fi

if [ '{{#if dotter.packages.work}}yes{{/if}}' = yes ] &&
    [ '{{#if dotter.packages.desktop-macos}}mac{{/if}}{{#if dotter.packages.desktop-linux}}linux{{/if}}' ]; then
    /bin/sh scripts/trust-rtk.sh
fi
