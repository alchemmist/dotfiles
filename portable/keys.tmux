# Use the current prefix. No global bindings except Shift+Enter (CSI u).
bind c new-window -c "#{pane_current_path}"
bind - split-window -v -c "#{pane_current_path}"
bind = split-window -h -c "#{pane_current_path}"

bind -r h select-pane -L
bind -r k select-pane -U
bind -r j select-pane -D
bind -r l select-pane -R
bind -r H resize-pane -L 2
bind -r J resize-pane -D 2
bind -r K resize-pane -U 2
bind -r L resize-pane -R 2

set -g extended-keys on
# extended-keys-format was introduced in tmux 3.5.
set -gq extended-keys-format csi-u
bind-key -n S-Enter send-keys Escape "[13;2u"
