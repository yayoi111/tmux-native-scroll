# tmux-native-scroll

[日本語](README.ja.md) · [MIT](LICENSE) · [Tests](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

Scroll one line from the first wheel tick. Hover over another pane to read its history while your keyboard stays in the pane where you were typing.

| Upward wheel events | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: |
| tmux 3.6b defaults, lines moved | 0 | 5 | 10 | 15 |
| tmux-native-scroll, lines moved | 1 | 2 | 3 | 4 |

The first tick enters native copy mode **and** scrolls. Scroll back to the bottom to resume typing. Trackpad momentum comes from your terminal. tmux moves by whole rows. All wheel handling runs inside tmux, with no per-event shell process, timer, or background service.

## Install

Requires **tmux 3.4+** and a terminal that sends wheel events. The plugin works with vi and emacs copy mode.

With [TPM](https://github.com/tmux-plugins/tpm), place these lines before the TPM initialization line in `~/.tmux.conf`. Put this plugin after any other plugin that binds the wheel.

```tmux
set -g mouse on
set -g @plugin 'yayoi111/tmux-native-scroll'
```

Reload the configuration, then press **prefix + I** (uppercase i).

<details>
<summary>Manual install</summary>

```sh
git clone https://github.com/yayoi111/tmux-native-scroll.git ~/.tmux/tmux-native-scroll
```

Add these lines to the end of `~/.tmux.conf`.

```tmux
set -g mouse on
source-file ~/.tmux/tmux-native-scroll/scroll.conf
```

Run `tmux source-file ~/.tmux.conf` in your shell. The wheel bindings apply immediately.

</details>

## Tune the wheel

Try `tmux set -g @native-scroll-lines 2` in a shell. The next tick uses the new value. To keep it, add the corresponding setting to `~/.tmux.conf`.

```tmux
set -g @native-scroll-lines 1
```

Use **1** for fine trackpad movement, **2–3** for a wheel, or **5** for tmux's usual step size. Valid values are 1–9. An unset or invalid value falls back to 1.

## Codex and Claude Code (optional)

Fullscreen apps can keep the conversation in their own memory. For native search and copy, launch the CLI in its inline mode inside tmux.

```sh
codex --no-alt-screen
CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1 claude
```

To make that automatic in interactive Bash or Zsh, add **one** line to `~/.bashrc` or `~/.zshrc`, using your installation path.

```sh
# TPM
source ~/.tmux/plugins/tmux-native-scroll/scroll.sh
# Manual installation, use this line instead
# source ~/.tmux/tmux-native-scroll/scroll.sh
```

Open a new pane and run `codex` or `claude` as usual. To continue a conversation, exit the old CLI when ready and use `codex resume` or `claude --resume` in the project directory. Running processes keep their current display mode. Previously hidden history only becomes available to tmux if the application prints it again.

- `tmux-scroll` shows each pane's wheel handler, alternate-screen flag and history usage. Look for `wheel=tmux  alt=0`.
- `command codex` and `command claude` bypass the shell functions for one launch.
- The integration preserves existing aliases and functions. It leaves non-interactive shells and shells outside tmux alone.
- [Codex fullscreen](https://github.com/openai/codex/discussions/49129) features depend on the selected view. [Claude Code attached background sessions](https://code.claude.com/docs/en/fullscreen) always use fullscreen.

## Behavior and limits

- Applications that request mouse input keep receiving wheel events. On an alternate screen without mouse reporting, the wheel can access existing tmux history, as in [tmux 3.5a](https://github.com/tmux/tmux/blob/3.5a/key-bindings.c#L425). A pane with no history stays ready for input.
- Mouse-initiated copy mode exits at the bottom while you only scroll. After a selection or search, use your usual cancel key (`q` in vi mode).
- The plugin replaces `WheelUpPane` in the root table and both vertical wheel bindings in `copy-mode` and `copy-mode-vi`. It leaves your keyboard, clipboard, mouse drag, and history limit settings intact.
- To remove it, delete the plugin or source lines and open a fresh shell. Existing servers keep bindings until you restore your previous bindings or start a new server.

## Development

Run `make test` with Python 3.9+, tmux, Bash and Zsh. Tests send terminal mouse events to an isolated tmux server and use local stand-ins for both CLIs. `make lint` also requires ShellCheck.
