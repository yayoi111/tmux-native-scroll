"""Layer Codex-only bindings over the user's existing tmux key table."""
from pathlib import Path
import re
import subprocess


def tmux(*args, data=None):
    return subprocess.run(["tmux", *args], input=data, text=True, check=True,
                          stdout=subprocess.PIPE).stdout


# Linux tmux can preserve relative argv[0] paths such as ./codex.
ACTIVE = ("#{&&:#{==:#{b:pane_current_command},codex},"
          "#{&&:#{alternate_on},#{&&:#{==:#{pane_in_mode},0},"
          "#{!=:#{@native-scroll-codex},off}}}}")
READER = "python3 -I #{q:@native-scroll-reader} #{pane_id} #{q:client_name}"
USE_READER = "#{==:#{@native-scroll-wheel},reader}"
PENDING = "@native-scroll-pending"
COUNT = "#{" + PENDING + "}"
LOADING = "#{!=:" + COUNT + ",}"
INC = "#{e|+:" + COUNT + ",1}"
POSITIVE = "#{>:" + COUNT + ",0}"
DEC = "#{e|-:" + COUNT + ",1}"
UP = f"""
    if-shell -F -t = '{LOADING}' {{
        set-option -pF -t = {PENDING} '{INC}'
    }} {{
        set-option -p -t = {PENDING} 1
        run-shell -b -t = '{READER} wheel'
    }}
"""
DOWN = f"""
    if-shell -F -t = '{POSITIVE}' {{
        set-option -pF -t = {PENDING} '{DEC}'
    }}
"""


# The composer, activity line and footer can occupy the bottom eight rows.
# mouse_y is pane-relative and zero based, including in a vertical split.
OVER_FOOTER = ("#{&&:#{mouse_any_flag},#{&&:#{mouse_sgr_flag},"
               "#{&&:#{e|>=:#{pane_width},4},#{&&:#{e|>=:#{pane_height},6},"
               "#{e|>=:#{mouse_y},#{e|-:#{pane_height},8}}}}}}")


def live_wheel(button):
    # Codex ignores wheel reports outside the transcript. Re-address those
    # to column 4, row 3, but only when the pane has enabled SGR mouse input.
    report = f"\x1b[<{button};4;3M"
    packet = " ".join(f"{byte:02x}" for byte in report.encode("ascii"))
    return (f"if-shell -F -t = '{OVER_FOOTER}' "
            f"{{ send-keys -H -t = {packet} }} {{ send-keys -M -t = }}")


def wheel_action(history, button):
    return (f"if-shell -F -t = '{USE_READER}' {{ {history} }} "
            f"{{ {live_wheel(button)} }}")


# copy-mode shows the shell history above the alternate screen. Exit it
# before forwarding the *same* wheel event, unless text is being selected.
IN_COPY = ("#{&&:#{==:#{b:pane_current_command},codex},"
           "#{&&:#{alternate_on},#{&&:#{==:#{pane_mode},copy-mode},"
           "#{&&:#{mouse_any_flag},#{&&:#{!=:#{@native-scroll-codex},off},"
           "#{!=:#{@native-scroll-wheel},reader}}}}}}")
SELECTING = "#{||:#{selection_active},#{selection_present}}"


def copy_wheel(button):
    return (f"if-shell -F -t = '{SELECTING}' {{ }} "
            f"{{ send-keys -X -t = cancel ; {live_wheel(button)} }}")


# tmux's built-in copy-mode -M starts an auto-scroll timer at the top edge.
# If there is shell history above Codex, anchor the cursor on mouse-down
# and extend the selection with the copy-mode commands instead. Sending a
# mouse key without coordinates starts a keyboard selection (no drag timer).
BOUNDED = ("#{&&:#{history_size},#{&&:#{mouse_any_flag},"
           "#{!=:#{@native-scroll-wheel},reader}}}")
ANCHOR = ("select-pane -Z -t = ; "
          f"if-shell -F -t = '{BOUNDED}' "
          "{ copy-mode -H -t = ; send-keys -X -t = clear-selection }")
COPY = {
    "WheelUpPane": copy_wheel(64),
    "WheelDownPane": copy_wheel(65),
    "MouseDown1Pane": ("if-shell -F '#{==:#{mouse_x},}' "
                       "{ send-keys -X begin-selection } "
                       "{ select-pane -Z -t = ; send-keys -X -t = clear-selection }"),
    "MouseDrag1Pane": ("if-shell -F -t = '#{==:#{selection_active},0}' "
                       "{ send-keys -t = MouseDown1Pane } ; "
                       "send-keys -X -t = rectangle-off"),
    "MouseUp1Pane": "send-keys -X -t = cancel",
}


ROOT = {
    "WheelUpPane": wheel_action(UP, 64),
    "WheelDownPane": wheel_action(DOWN, 65),
    "MouseDown1Pane": ANCHOR,
    "SecondClick1Pane": "",
    "MouseUp1Pane": "",
    "MouseDown2Pane": "select-pane -t =",
    "MouseUp2Pane": "",
    "MouseDown3Pane": "select-pane -t =",
    "MouseUp3Pane": "",
    "MouseDrag1Pane": "copy-mode -M -t =",
    "DoubleClick1Pane": ("select-pane -t = ; copy-mode -H -t = ; send -X -t = select-word ; "
                         "run-shell -d 0.3 ; send -X -t = copy-pipe-and-cancel"),
    "TripleClick1Pane": ("select-pane -t = ; copy-mode -H -t = ; send -X -t = select-line ; "
                         "run-shell -d 0.3 ; send -X -t = copy-pipe-and-cancel"),
}
PREFIX = {"[": f"run-shell -b '{READER} key'"}


def original_action(key, previous):
    """Recover the user's fallback on upgrade. Skip current bindings."""
    if "@native-scroll-codex" not in previous:
        return previous
    # Only replace the plugin action on upgrade. The final branch holds
    # the user's original binding, which may itself contain conditionals.
    if key in ("WheelUpPane", "WheelDownPane") and PENDING in previous:
        if OVER_FOOTER in previous:
            return None
        separator = (" } { send-keys -M -t = } } { " if USE_READER in previous
                     else " } } { ")
    elif key == "MouseDown1Pane" and previous.startswith(
            f'if-shell -F -t = "{ACTIVE}" {{ select-pane -t = }} {{ '):
        separator = " } { "
    elif key == "[" and "@native-scroll-reader" in previous and USE_READER not in previous:
        separator = " } { "
    else:
        return None
    _, boundary, fallback = previous.partition(separator)
    return fallback[:-2] if boundary and fallback.endswith(" }") else None


def install():
    # list-keys renders commands that tmux can parse again. Preserve the old
    # action in the false branch, including custom bindings and tmux defaults.
    lines = []
    for table, mapping, active in [
        ("root", ROOT, ACTIVE),
        ("prefix", PREFIX, "#{&&:" + ACTIVE + "," + USE_READER + "}"),
        ("copy-mode", COPY, IN_COPY),
        ("copy-mode-vi", COPY, IN_COPY),
    ]:
        current = tmux("list-keys", "-T", table)
        for key, command in mapping.items():
            match = re.search(r"^bind-key\s+(-r\s+)?-T\s+" + table + r"\s+" + re.escape(key)
                              + r"\s+(.+)$", current, re.MULTILINE)
            repeat = "-r " if match and match.group(1) else ""
            default = "send-keys -M" if table == "root" else ""
            previous = original_action(key, match.group(2) if match else default)
            if previous is None:
                continue
            target = "" if table == "prefix" else "-t ="
            previous = previous.replace(r" \; ", " ; ")
            lines.append(
                f"bind-key {repeat}-T {table} '{key}' if-shell -F {target} '{active}' "
                f"{{ {command} }} {{ {previous} }}\n"
            )
    tmux("set", "-g", "@native-scroll-reader", str(Path(__file__).with_name("reader.py")))
    if lines:
        tmux("source-file", "-n", "-", data="".join(lines))
        tmux("source-file", "-", data="".join(lines))


if __name__ == "__main__":
    install()
