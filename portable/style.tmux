# Appearance only. Preserve the existing status text, titles and external commands.
set -g status-position top
set -g status-justify absolute-centre

set -g status-style "fg=#8a8a8a,bg=default,none"
set -g window-status-style "fg=#8a8a8a,bg=default,none"
set -g window-status-last-style "fg=#36570e,bg=default,none"
set -g window-status-current-style "fg=#5b9018,bg=default,bold"
set -g window-status-format "#I #W"
set -g window-status-current-format "#I #W"
set -g window-status-separator " "

set -g pane-border-style "fg=#303030,bg=default"
set -g pane-active-border-style "fg=#6aa84f,bg=default"
set -g popup-style "bg=default,fg=default"
set -g popup-border-style "fg=#303030,bg=default"

set -g message-style "fg=#8a8a8a,bg=default,none"
set -g message-command-style "fg=#8fce72,bg=default,none"

set -g mode-style "fg=#6aa84f,bg=default,none"
