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


def wheel_action(history):
    # Only the wheel goes to the live transcript. Avoid opening a second
    # surface or starting a shell on the high-frequency input path.
    return (f"if-shell -F -t = '{USE_READER}' "
            f"{{ {history} }} {{ send-keys -M -t = }}")


ROOT = {
    "WheelUpPane": wheel_action(UP),
    "WheelDownPane": wheel_action(DOWN),
    "MouseDown1Pane": "select-pane -t =",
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
    """Recover the user's fallback on a v0.2 upgrade. Skip current bindings."""
    if "@native-scroll-codex" not in previous:
        return previous
    if "@native-scroll-wheel" in previous:
        return None
    # tmux prints the old wheel action as nested if-shells, and the old
    # keyboard reader as one if-shell. The last branch is the user's action.
    if key in ("WheelUpPane", "WheelDownPane") and PENDING in previous:
        separator = " } } { "
    elif key == "[" and "@native-scroll-reader" in previous:
        separator = " } { "
    else:
        return None
    _, boundary, fallback = previous.partition(separator)
    return fallback[:-2] if boundary and fallback.endswith(" }") else None


def install():
    # list-keys renders commands that tmux can parse again. Preserve the old
    # action in the false branch, including custom bindings and tmux defaults.
    lines = []
    for table, mapping in [("root", ROOT), ("prefix", PREFIX)]:
        current = tmux("list-keys", "-T", table)
        for key, command in mapping.items():
            match = re.search(r"^bind-key\s+(-r\s+)?-T\s+" + table + r"\s+" + re.escape(key)
                              + r"\s+(.+)$", current, re.MULTILINE)
            repeat = "-r " if match and match.group(1) else ""
            default = "send-keys -M" if table == "root" else ""
            previous = original_action(key, match.group(2) if match else default)
            if previous is None:
                continue
            target = "-t =" if table == "root" else ""
            active = ACTIVE if table == "root" else "#{&&:" + ACTIVE + "," + USE_READER + "}"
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
