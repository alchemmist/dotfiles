#!/bin/sh
set -eu

# A configured hooks directory may be shared by unrelated repositories.
if git config --get core.hooksPath >/dev/null; then
    echo 'core.hooksPath is configured; manage it yourself (run make precommit).' >&2
    exit 1
elif [ "$?" -ne 1 ]; then
    exit 1
fi
hook=$(git rev-parse --git-path hooks/pre-commit)

contents() {
    cat <<'EOF'
#!/bin/sh
# Managed by dotfiles/scripts/precommit-hook.sh
exec make precommit
EOF
}

if [ -e "$hook" ] || [ -L "$hook" ]; then
    if [ -L "$hook" ] || [ ! -f "$hook" ] || ! contents | cmp -s - "$hook"; then
        echo "Refusing to modify an unmanaged hook: $hook" >&2
        exit 1
    fi
fi

case ${1-} in
    install)
        if [ ! -f "$hook" ]; then
            mkdir -p "$(dirname "$hook")"
            (set -C; contents > "$hook")
        fi
        chmod +x "$hook"
        ;;
    uninstall) rm -f "$hook" ;;
    *) echo "Usage: $0 install|uninstall" >&2; exit 2 ;;
esac
