# Source from interactive Zsh. Register widgets without taking over key bindings.
[[ -o interactive ]] || return 0

_dotfiles_insert_path() {
    emulate -L zsh
    local selection
    local -a preview
    (( $+commands[bat] )) && preview=(--preview 'bat --color=always -- {}')
    if IFS= read -r -d '' selection < <(
        command find . -print0 2>/dev/null |
            command fzf --read0 --print0 --reverse --height=40% "${preview[@]}"
    ); then
        LBUFFER+=${(q)selection}
    fi
    zle reset-prompt
}

_dotfiles_yazi_cd() {
    emulate -L zsh
    local tmp dest
    tmp=$(command mktemp "${TMPDIR:-/tmp}/dotfiles-yazi.XXXXXXXX") || return 1
    {
        if command yazi --cwd-file="$tmp"; then
            dest=$(<"$tmp")
            if [[ -d $dest && $dest != $PWD ]]; then
                builtin cd -- "$dest"
            fi
        fi
    } always {
        command rm -f -- "$tmp"
        zle reset-prompt
    }
}

if (( $+commands[fzf] )); then
    zle -N dotfiles-insert-path _dotfiles_insert_path
fi
if (( $+commands[yazi] )); then
    zle -N dotfiles-yazi-cd _dotfiles_yazi_cd
fi
