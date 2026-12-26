
# Kiro CLI pre block. Keep at the top of this file.
[[ -f "${HOME}/Library/Application Support/kiro-cli/shell/zshrc.pre.zsh" ]] && builtin source "${HOME}/Library/Application Support/kiro-cli/shell/zshrc.pre.zsh"

typeset -U path fpath
# Old tmux servers may pass Linux paths that trigger macOS /home automounts.
if [[ $OSTYPE == darwin* ]]; then
  path=("${(@)path:#/home/alchemmist/*}")
fi
export PNPM_HOME="$HOME/.local/share/pnpm"
if [[ $OSTYPE == linux* ]]; then
  export QT_QPA_PLATFORM=wayland
  export GOPATH="$HOME/applications/go"
  export OLLAMA_VULKAN=1
  export ANDROID_HOME=/opt/android-sdk
  export ANDROID_SDK_ROOT="$ANDROID_HOME"
else
  export GOPATH="$HOME/go"
fi

# First match wins. (N-/) keeps existing directories, including symlinks;
# nOn[1] picks just the newest version when several are installed.
path=(
  "$HOME/.local/bin" "$PNPM_HOME"(N-/) "$HOME/perl5/bin"(N-/)
  "$HOME/.cargo/bin"(N-/) "$HOME/.npm-global/bin"(N-/) "$HOME/.elan/bin"(N-/)
  "$GOPATH/bin"(N-/) "$HOME"/.python<->.<->/bin(N-/nOn[1])
  "$HOME/code/CU-lms-wrapper/src-tauri/target/release"(N-/)
  "$HOME/code/syncthing-wrapper/src-tauri/target/release"(N-/)
  /usr/local/bin(N-/) "$HOME/scripts" "$HOME/bin" "${path[@]}"
)
if [[ $OSTYPE == linux* ]]; then
  path=(
    "$ANDROID_SDK_ROOT/emulator"(N-/) "$ANDROID_SDK_ROOT/platform-tools"(N-/)
    "$ANDROID_SDK_ROOT/cmdline-tools/latest/bin"(N-/)
    "${JAVA_HOME:-/usr/lib/jvm/default}/bin"(N-/)
    "$HOME/applications/localports/target/release"(N-/)
    "$HOME/applications/keywords/build"(N-/) "$HOME/applications/codefetch/build"(N-/)
    "$HOME"/.local/share/gem/ruby/<->.<->.<->/bin(N-/nOn[1])
    "$HOME/time-desktop-linux-x64"(N-/)
    /usr/local/texlive/<->/bin/"$MACHTYPE"-linux(N-/nOn[1])
    "${path[@]}"
  )
fi
export PATH

export XDG_DATA_HOME="$HOME/.local/share"

export OZONE_PLATFORME=wayland
export CHROME_EXECUTABLE=google-chrome-stable

export TERM=xterm-256color

export _ZO_DOCTOR=0

#export WAYLAND_DISPLAY=''
# Path to your Oh My Zsh installation.
export ZSH="$HOME/.oh-my-zsh"

# Set name of the theme to load --- if set to "random", it will
# load a random theme each time Oh My Zsh is loaded, in which case,
# to know which specific one was loaded, run: echo $RANDOM_THEME
# See https://github.com/ohmyzsh/ohmyzsh/wiki/Themes
ZSH_THEME="" # Starship owns the prompt.

export EDITOR="nvim"
export STARSHIP_CONFIG=~/.config/starship/starship.toml

# Set list of themes to pick from when loading at random
# Setting this variable when ZSH_THEME=random will cause zsh to load
# a theme from this variable instead of looking in $ZSH/themes/
# If set to an empty array, this variable will have no effect.
# ZSH_THEME_RANDOM_CANDIDATES=( "robbyrussell" "agnoster" )

# Uncomment the following line to use case-sensitive completion.
# CASE_SENSITIVE="true"

# Uncomment the following line to use hyphen-insensitive completion.
# Case-sensitive completion must be off. _ and - will be interchangeable.
# HYPHEN_INSENSITIVE="true"

# Uncomment one of the following lines to change the auto-update behavior
# zstyle ':omz:update' mode disabled  # disable automatic updates
# zstyle ':omz:update' mode auto      # update automatically without asking
# zstyle ':omz:update' mode reminder  # just remind me to update when it's time

# Uncomment the following line to change how often to auto-update (in days).
# zstyle ':omz:update' frequency 13

# Uncomment the following line if pasting URLs and other text is messed up.
# DISABLE_MAGIC_FUNCTIONS="true"

# Uncomment the following line to disable colors in ls.
# DISABLE_LS_COLORS="true"

# Uncomment the following line to disable auto-setting terminal title.
# DISABLE_AUTO_TITLE="true"

# Uncomment the following line to enable command auto-correction.
# ENABLE_CORRECTION="true"

# Uncomment the following line to display red dots whilst waiting for completion.
# You can also set it to another string to have that shown instead of the default red dots.
# e.g. COMPLETION_WAITING_DOTS="%F{yellow}waiting...%f"
# Caution: this setting can cause issues with multiline prompts in zsh < 5.7.1 (see #5765)
# COMPLETION_WAITING_DOTS="true"

# Uncomment the following line if you want to disable marking untracked files
# under VCS as dirty. This makes repository status check for large repositories
# much, much faster.
# DISABLE_UNTRACKED_FILES_DIRTY="true"

# Uncomment the following line if you want to change the command execution time
# stamp shown in the history command output.
# You can set one of the optional three formats:
# "mm/dd/yyyy"|"dd.mm.yyyy"|"yyyy-mm-dd"
# or set a custom format using the strftime function format specifications,
# see 'man strftime' for details.
# HIST_STAMPS="mm/dd/yyyy"

# Would you like to use another custom folder than $ZSH/custom?
# ZSH_CUSTOM=/path/to/new-custom-folder

# Which plugins would you like to load?
# Standard plugins can be found in $ZSH/plugins/
# Custom plugins may be added to $ZSH_CUSTOM/plugins/
# Example format: plugins=(rails git textmate ruby lighthouse)
# Add wisely, as too many plugins slow down shell startup.

plugins=(
    git
    gitfast
    vi-mode
    you-should-use
)

fpath=(~/.zsh/completions "${fpath[@]}")
[[ -r "$ZSH/oh-my-zsh.sh" ]] && source "$ZSH/oh-my-zsh.sh"

# User configuration

# export MANPATH="/usr/local/man:$MANPATH"

# You may need to manually set your language environment
# export LANG=en_US.UTF-8

# Preferred editor for local and remote sessions
# if [[ -n $SSH_CONNECTION ]]; then
#   export EDITOR='vim'
# else
#   export EDITOR='mvim'
# fi

[[ -t 0 ]] && stty -ixon

alias tuxsay="cowsay -f tux"
alias nvim_clear_swap="rm -rf ~/.local/state/nvim/swap/*"
alias latex_clear_cache="rm -rf ~/latex/aux/* && rm -rf ~/latex/out/*"
alias tex_compile="latexmk -pdf -silent -c -outdir=. -auxdir=$HOME/.cache/latex/aux"
if [[ "$OSTYPE" == darwin* ]]; then
  alias xo="open"
else
  alias xo="xdg-open"
fi
alias cls="clear"
alias vim="/usr/bin/vim -u ~/.vimrc"

alias glog="git log --oneline --graph --decorate --all"
alias gacp="git add . && git commit --amend --no-edit && git push --force-with-lease"
alias gac="git add . && git commit --amend --no-edit"

alias pptx2pdf='libreoffice --headless --convert-to pdf'
alias mp42gif='~/scripts/mp42gif.sh'
alias mov2mp4='~/scripts/mov2mp4.sh'
alias cat='mycat'
alias ad="arc diff | lumen diff --stdin"
alias ndiff="nvimdiv"
alias python="python3"


hp-scan() {
    cd ~/Pictures/scans
    yes "" | /usr/bin/hp-scan -m color
    cd -
}

dot() {
    cd ~/code/dotfiles
    dotter --force $argv
    cd -
}

STOP_MESSAGE="!!!    STOP     !!!\nWHAT ARE YOU DOING?"

BLACK_LIST=(
    "/*"
    "/"
    "~"
    "~/*"
)

check_blacklist() {
    for str in "${BLACK_LIST[@]}"; do
        if [[ "$1" == "$str" ]]; then
            return 0
        fi
    done
    return 1
}


if (( $+commands[fzf] )); then
    source <(fzf --zsh)
    if [[ -r "$ZSH/custom/plugins/fzf-tab/fzf-tab.plugin.zsh" ]]; then
        source "$ZSH/custom/plugins/fzf-tab/fzf-tab.plugin.zsh"
    fi
fi
(( $+commands[starship] )) && eval "$(starship init zsh)"

# Keep the inherited agent (including SSH forwarding). Never spawn one per shell.
if [[ ! -S ${SSH_AUTH_SOCK:-} ]]; then
    if [[ -S "$HOME/.skotty/sock/default.sock" ]]; then
        export SSH_AUTH_SOCK="$HOME/.skotty/sock/default.sock"
    elif [[ -n $XDG_RUNTIME_DIR && -S "$XDG_RUNTIME_DIR/ssh-agent.socket" ]]; then
        export SSH_AUTH_SOCK="$XDG_RUNTIME_DIR/ssh-agent.socket"
    fi
fi

if [[ $OSTYPE == linux* && $TTY == /dev/tty[12] && -z $HYPRLAND_INSTANCE_SIGNATURE && -x ~/.local/bin/wlinitrc ]]; then
    exec ~/.local/bin/wlinitrc
fi

# Функция для fzf, запускает поиск из текущей директории
fzf-widget() {
    zle reset-prompt
    local file
    local -a preview
    (( $+commands[bat] )) && preview=(--preview 'bat {} --color=always')
    file=$(find . -print0 2>/dev/null | fzf --read0 --reverse --height=40% "${preview[@]}")
    if [[ -n $file ]]; then
        LBUFFER+="${(q)file}" # Вставляет выбранный файл в командную строку
    fi
    zle reset-prompt
}

# Функция для yazi с автопереходом и эмуляцией Enter
y-widget() {
    local tmp="$(mktemp -t "yazi-cwd.XXXXXX")" cwd
    yazi "$@" --cwd-file="$tmp"
    if cwd="$(command cat -- "$tmp")" && [ -n "$cwd" ] && [ "$cwd" != "$PWD" ]; then
        builtin cd -- "$cwd"
        zle reset-prompt
        zle accept-line # Эмулирует нажатие Enter
    fi
    rm -f -- "$tmp"
}

if [[ -t 1 ]]; then
    zle -N fzf-widget
    zle -N y-widget

    (( $+commands[fzf] )) && bindkey '^G' fzf-widget
    (( $+commands[yazi] )) && bindkey '^Y' y-widget

    bindkey -M viins '^[^?' backward-kill-word
    bindkey -M viins '^[' backward-kill-word
    bindkey -M viins '^H' backward-kill-word
fi

mycat() {
    if file --mime-type "$1" | grep -q 'image/'; then
        kitten icat --align left --scale-up "$1"
    else
        command cat "$1"
    fi
}

PERL5LIB="$HOME/perl5/lib/perl5${PERL5LIB:+:${PERL5LIB}}"
export PERL5LIB
PERL_LOCAL_LIB_ROOT="$HOME/perl5${PERL_LOCAL_LIB_ROOT:+:${PERL_LOCAL_LIB_ROOT}}"
export PERL_LOCAL_LIB_ROOT
PERL_MB_OPT="--install_base \"$HOME/perl5\""
export PERL_MB_OPT
PERL_MM_OPT="INSTALL_BASE=$HOME/perl5"
export PERL_MM_OPT


fzf-history-widget() {
    local selected extracted_with_perl=0
    local -a cmds
    local -a mbegin mend match

    setopt localoptions noglobsubst noposixbuiltins pipefail no_aliases no_glob no_ksharrays extendedglob 2> /dev/null

    local max_width=$(( COLUMNS > 100 ? 100 : COLUMNS - 10 ))
    local fzf_ui_opts="--height=30% --layout=reverse --border=rounded --info=inline --prompt='history> '"

    if zmodload -F zsh/parameter p:{commands,history} 2> /dev/null && [[ -n ${commands[perl]} ]]; then
        selected="$(
      printf '%s\t%s\000' "${(kv)history[@]}" |
      perl -0 -ne 'if (!$seen{(/^\s*[0-9]+\**\t(.*)/s, $1)}++) { s/\n/\n\t/g; print; }' |
      FZF_DEFAULT_OPTS=$(
        __fzf_defaults "" "-n2..,.. --scheme=history --bind=ctrl-r:toggle-sort,alt-r:toggle-raw --wrap-sign '\t↳ ' --highlight-line --multi $fzf_ui_opts --query=${(qqq)LBUFFER} --read0"
      ) \
      FZF_DEFAULT_OPTS_FILE='' COLUMNS=$max_width $(__fzfcmd)
    )"
        extracted_with_perl=1
    else
        selected="$(
      fc -rl 1 |
      __fzf_exec_awk '{ cmd=$0; sub(/^[ \t]*[0-9]+\**[ \t]+/, "", cmd); if (!seen[cmd]++) print $0 }' |
      FZF_DEFAULT_OPTS=$(
        __fzf_defaults "" "-n2..,.. --scheme=history --bind=ctrl-r:toggle-sort,alt-r:toggle-raw --wrap-sign '\t↳ ' --highlight-line --multi $fzf_ui_opts --query=${(qqq)LBUFFER}"
      ) \
      FZF_DEFAULT_OPTS_FILE='' COLUMNS=$max_width $(__fzfcmd)
    )"
    fi

    local ret=$?

    if [[ -n $selected ]]
    then
        if (
            (( extracted_with_perl )) && [[ $selected == <->$'\t'* ]]
            ) || (
            (( ! extracted_with_perl )) && [[ $selected == [[:blank:]]#<->(  |\* )* ]]
        )
        then
            for line in ${(ps:\n:)selected}
            do if (( extracted_with_perl ))
                then
                    if [[ $line == (#b)(<->)(#B)$'\t'* ]]
                    then
                        (( ${+history[${match[1]}]} )) && cmds+=("${history[${match[1]}]}")
                    fi
                elif [[ $line == [[:blank:]]#(#b)(<->)(#B)(  |\* )* ]]
                then
                    zle .push-line
                    zle vi-fetch-history -n ${match[1]}
                    (( ${#BUFFER} )) && cmds+=("${BUFFER}")
                    BUFFER=""
                    zle .get-line
                fi
            done

            if (( ${#cmds[@]} ))
            then
                BUFFER="${(pj:\n:)${(@)cmds%%$'\n'#}}"
                CURSOR=${#BUFFER}
            fi
        else
            LBUFFER="$selected"
        fi
    fi

    zle reset-prompt
    return $ret
}

if (( $+functions[__fzf_defaults] && $+functions[__fzfcmd] )); then
    zle -N fzf-history-widget
    bindkey '^R' fzf-history-widget
fi

autoload -Uz add-zsh-hook

function _pinglo_preexec() {
  local raw="$1"

  if [[ "$raw" == ' '* ]]; then
    export PINGLO_TRACKED_CMD="${raw# }"
    pinglo start --cmd "$PINGLO_TRACKED_CMD" --cwd "$PWD" >/dev/null 2>&1
  else
    unset PINGLO_TRACKED_CMD
  fi
}

function _pinglo_precmd() {
  local exit_code=$?
  if [[ -n "$PINGLO_TRACKED_CMD" ]]; then
    pinglo done --cmd "$PINGLO_TRACKED_CMD" --cwd "$PWD" --exit-code "$exit_code" >/dev/null 2>&1
    unset PINGLO_TRACKED_CMD
  fi
}

if (( $+commands[pinglo] )); then
    add-zsh-hook preexec _pinglo_preexec
    add-zsh-hook precmd _pinglo_precmd
fi

function tmux-safe-clear() {
  zle -I
  command clear
  zle reset-prompt
  zle redisplay
}

zle -N tmux-safe-clear
bindkey '^L' tmux-safe-clear

export NVM_DIR="$HOME/.nvm"
_nvm_script=$NVM_DIR/nvm.sh
[[ -s $_nvm_script ]] || _nvm_script=/opt/homebrew/opt/nvm/nvm.sh
if [[ -s $_nvm_script ]]; then
  _nvm_default=''
  [[ -r $NVM_DIR/alias/default ]] && read -r _nvm_default < "$NVM_DIR/alias/default"
  _nvm_bin=$NVM_DIR/versions/node/v${_nvm_default#v}/bin
  _nvm_project=$PWD
  while [[ $_nvm_project != / && ! -f $_nvm_project/.nvmrc ]]; do _nvm_project=${_nvm_project:h}; done
  if [[ -x $_nvm_bin/node && ! -f $_nvm_project/.nvmrc ]]; then
    path=("$_nvm_bin" "${path[@]}")
    nvm() { unfunction nvm; source "$_nvm_script" --no-use && nvm "$@"; }
  else
    source "$_nvm_script"
  fi
  unset _nvm_bin _nvm_default _nvm_project
fi
path=("$HOME/.opencode/bin"(N-/) "${path[@]}" "$HOME/.lmstudio/bin"(N-/))

# Async cache для starship-промпта: номер PR (git → GitHub, arc → Arcanum).
# Git и Arc взаимоисключающие. Контекст определяем дёшево (walk вверх за .arc/.git),
# поиск PR НЕ на render-пути: при протухшем кэше дёргаем фоновый рефрешер, а
# starship-модули (ghpr / arc_pr) просто `cat`-ают готовый файл. Никогда не блокирует.
function _starship_vcs_precmd() {
  emulate -L zsh
  unset STARSHIP_GH_PR STARSHIP_ARC_BASE STARSHIP_DANGER

  # --- Arc-репозиторий? Дешёвый поиск .arc вверх по дереву (стоп до $HOME, чтобы
  #     не словить глобальный ~/.arc). Внутри Аркадии ветку/PR берём через arc. ---
  local d=$PWD found=''
  while [[ -n $d && $d != $HOME && $d != / ]]; do
    [[ -d $d/.arc ]] && { found=1; break; }
    d=${d:h}
  done
  if [[ -n $found ]]; then
    # $d — корень рабочей копии (каталог с .arc). НИКАКИХ вызовов arc здесь:
    # всю медленную работу делает фоновый arc-refresh.sh, промпт читает кэш.
    local root=$d
    local dir=${XDG_RUNTIME_DIR:-/tmp}/starship-arc
    local hash=$(print -r -- "$root" | cksum | cut -d' ' -f1)
    local base="$dir/$hash"
    export STARSHIP_ARC_BASE="$base"
    command mkdir -p $dir 2>/dev/null
    local mt=0
    zmodload -F zsh/stat b:zstat 2>/dev/null && zstat -A reply +mtime $base.branch 2>/dev/null && mt=$reply[1]
    zmodload zsh/datetime 2>/dev/null
    if (( ${EPOCHSECONDS:-0} - mt > 2 )); then          # кэш протух (>2с) — рефреш в фоне
      ( ~/.config/starship/arc-refresh.sh "$root" "$base" &>/dev/null &! )
    fi
    return
  fi

  # --- Git-репозиторий? root+branch считаем в шелле, без форков ---
  local root=$PWD
  while [[ $root != / && ! -e $root/.git ]]; do root=${root:h}; done
  if [[ -e $root/.git ]]; then
    local head branch=''
    if [[ -r $root/.git/HEAD ]]; then
      read -r head < $root/.git/HEAD
      [[ $head == 'ref: refs/heads/'* ]] && branch=${head#ref: refs/heads/}
    fi
    local dir=${XDG_CACHE_HOME:-$HOME/.cache}/starship-gh
    local base=$dir/${root//[^A-Za-z0-9._-]/_}__${branch//[^A-Za-z0-9._-]/_}
    export STARSHIP_GH_PR=$base.pr
    local mt=0
    zmodload -F zsh/stat b:zstat 2>/dev/null && zstat -A reply +mtime $base.pr 2>/dev/null && mt=$reply[1]
    zmodload zsh/datetime 2>/dev/null
    if (( ${EPOCHSECONDS:-0} - mt > 60 )); then
      command mkdir -p $dir 2>/dev/null
      ( ~/.config/starship/gh-prompt.py refresh "$root" "$branch" "$base" &>/dev/null &! )
    fi
  fi
}
(( $+commands[starship] )) && add-zsh-hook precmd _starship_vcs_precmd

function ssh_tmux_deimos() {
  local tmux_bin="~/bin/tmux.appimage"
  local session

  session=$(
    ssh deimos.vla.yp-c.yandex.net \
      "$tmux_bin ls" |
      sed 's/:.*//' |
      fzf \
        --height=~25% \
        --layout=reverse \
        --border \
        --prompt='tmux session > '
  )

  [[ -z "$session" ]] && return

  exec ssh -t deimos.vla.yp-c.yandex.net \
    "$tmux_bin attach -t '$session'"
}

function _ssh_tmux_deimos_widget() {
  zle -I
  ssh_tmux_deimos
  zle reset-prompt
}

if (( $+commands[fzf] )); then
  zle -N _ssh_tmux_deimos_widget
  bindkey '^K' _ssh_tmux_deimos_widget
fi
if (( $+commands[brew] )); then
  path=("${HOMEBREW_PREFIX:-${commands[brew]:h:h}}/opt/llvm/bin"(N-/) "${path[@]}")
fi

[ -f ~/.zshrc.local ] && source ~/.zshrc.local

# >>> stefania-customize >>>
# Командные переменные Стефании. Источник правды — сам файл;
# значения отсюда не читай, только source.
[ -f "${STEFANIA_HOME:-$HOME/.stefania}/customize.env" ] && source "${STEFANIA_HOME:-$HOME/.stefania}/customize.env"
# <<< stefania-customize <<<

if (( $+functions[_dotfiles_after_customize] )); then
  _dotfiles_after_customize
  unfunction _dotfiles_after_customize
fi

if [[ "$OSTYPE" == darwin* ]]; then
  alias arc-wt="$HOME/bin/arc-wt"
fi

if command -v zoxide >/dev/null 2>&1; then
  eval "$(zoxide init zsh)"
  alias cd='z'

  zi-widget() {
    zle -I
    zi
    local status=$?
    zle reset-prompt
    return "$status"
  }

  zle -N zi-widget
  bindkey -M emacs '^J' zi-widget
  bindkey -M viins '^J' zi-widget
  bindkey -M vicmd '^J' zi-widget
fi

if command -v podman >/dev/null 2>&1; then
  # Cache discovery briefly; the socket need not exist while the VM is off.
  _podman_cache=${XDG_CACHE_HOME:-$HOME/.cache}/podman-shell/socket
  _podman_hits=("$_podman_cache"(N.m-5))
  if (( $#_podman_hits )); then
    read -r podman_socket < "$_podman_cache"
  elif podman_socket=$(podman machine inspect --format '{{.ConnectionInfo.PodmanSocket.Path}}' 2>/dev/null) && [[ -n $podman_socket ]]; then
    (umask 077; mkdir -p "${_podman_cache:h}" && print -r -- "$podman_socket" > "$_podman_cache.$$" && mv -f "$_podman_cache.$$" "$_podman_cache")
  fi
  [[ -n $podman_socket ]] && export DOCKER_HOST="unix://$podman_socket"
  unset podman_socket _podman_cache _podman_hits
fi

if [ -f "$HOME/.config/yastore/tvmtool.env" ]; then
  source "$HOME/.config/yastore/tvmtool.env"
fi
export TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE=/var/run/docker.sock
export TESTCONTAINERS_RYUK_DISABLED=true
export YASTORE_USE_TESTCONTAINERS=true

# Managed by adv/frontend/scripts/install-internal-root-ca.sh
if [ -f "$HOME/.ssl/certs/YandexInternalRootCA.pem" ]; then
  export NODE_EXTRA_CA_CERTS="$HOME/.ssl/certs/YandexInternalRootCA.pem"
fi

# alias antex='antex --no-daemon --dangerously-bypass-approvals-and-sandbox'
function pi() {
  command "$HOME/.local/bin/pi" "$@"
}
