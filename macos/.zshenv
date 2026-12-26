# Interactive shells load overrides after customize.env in .zshrc.
if [[ ! -o interactive && -f "$HOME/.config/shell/secrets-after-customize.zsh" ]]; then
    . "$HOME/.config/shell/secrets-after-customize.zsh"
fi

if [ -f "$HOME/.cargo/env" ]; then
    . "$HOME/.cargo/env"
fi

if [[ ! -S ${SSH_AUTH_SOCK:-} && -S "$HOME/.skotty/sock/default.sock" ]]; then
    export SSH_AUTH_SOCK="$HOME/.skotty/sock/default.sock"
fi
