# shellcheck shell=bash
# Optional interactive helper. Codex itself always keeps its normal settings.
[[ $- == *i* && -n ${TMUX:-} ]] || return 0

tmux-scroll() {
    case ${1:-status} in
        on|off) tmux set-option -g @native-scroll-codex "$1" || return ;;
        live|reader) tmux set-option -g @native-scroll-wheel "$1" || return ;;
        status) ;;
        *) printf '%s\n' 'Usage: tmux-scroll [on|off|live|reader|status]' >&2; return 2 ;;
    esac
    tmux list-panes -a -f '#{==:#{b:pane_current_command},codex}' -F '#{session_name}:#{window_index}.#{pane_index}  codex  #{?alternate_on,#{?#{==:#{@native-scroll-codex},off},app,#{?#{==:#{@native-scroll-wheel},reader},tmux reader,live + tmux copy}},inline}  alt=#{alternate_on}  history=#{history_size}/#{history_limit}'
}
