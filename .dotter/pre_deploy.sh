#!/bin/sh
# Dotter renders these conditions from the resolved packages, including dependencies.
set -eu
umask 077
mkdir -p .dotter/cache
chmod 700 .dotter/cache

if [ '{{#if dotter.packages.agents}}yes{{/if}}' = yes ]; then
    python3 .dotter/skills.py --check {{#if dotter.packages.work}}--work{{/if}}
fi

if [ '{{#if dotter.packages.desktop-macos}}yes{{/if}}' = yes ]; then
    [ "$(uname -s)" = Darwin ] || { echo 'desktop-macos requires macOS' >&2; exit 1; }
    profile='{{#if dotter.packages.work}}work{{else}}personal{{/if}}'
    /bin/zsh -f scripts/bootstrap-macos.zsh "$profile" preflight
    /usr/bin/python3 scripts/deploy-macos.py render --profile "$profile"
fi

if [ '{{#if dotter.packages.agents}}yes{{/if}}' = yes ]; then
    python3 scripts/sync-agent-settings.py render --root "$PWD"
fi
