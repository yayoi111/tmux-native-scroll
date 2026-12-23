# shellcheck shell=bash
# Optional interactive Bash and Zsh integration. Do not export these functions.
[[ $- == *i* && -n ${TMUX:-} ]] || return 0

_tmux_scroll_codex_inline() {
    local arg
    [[ -t 0 && -t 1 ]] || return 1
    case ${1-} in
        exec|e|review|app-server|exec-server|completion|mcp|login|logout|help|--help|-h|--version|-V)
            return 1 ;;
    esac
    for arg in "$@"; do
        case $arg in
            --) break ;;
            --no-alt-screen|tui.alternate_screen=*|tui.fullscreen_transcript=*|\
            --config=tui.alternate_screen=*|--config=tui.fullscreen_transcript=*) return 1 ;;
        esac
    done
    return 0
}

# Preserve existing aliases and shell functions. "command codex" and
# "command claude" still launch the unmodified executables.
if ! alias codex >/dev/null 2>&1 && ! typeset -f codex >/dev/null; then
    function codex {
        if _tmux_scroll_codex_inline "$@"; then
            set -- --no-alt-screen "$@"
        fi
        command codex "$@"
    }
fi

if ! alias claude >/dev/null 2>&1 && ! typeset -f claude >/dev/null; then
    function claude {
        if [[ -t 0 && -t 1 && -z ${CLAUDE_CODE_NO_FLICKER+x} &&
              -z ${CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN+x} &&
              ${1-} != -p && ${1-} != --print ]]; then
            CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1 command claude "$@"
        else
            command claude "$@"
        fi
    }
fi

tmux-scroll() {
    tmux list-panes -a -F '#{session_name}:#{window_index}.#{pane_index}  #{pane_current_command}  wheel=#{?mouse,#{?pane_in_mode,#{pane_mode},#{?mouse_any_flag,app,tmux}},off}  alt=#{alternate_on}  history=#{history_size}/#{history_limit}'
}
