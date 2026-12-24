# tmux-native-scroll

[日本語](README.ja.md) · [MIT](LICENSE) · [Tests](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

Use **tmux selection and scrollback in fullscreen Codex CLI**. Drag over visible text to copy it. Scroll up to read earlier messages above the prompt, with your draft still in view. Works with an already running local Codex session.

| Action | Result |
| --- | --- |
| Drag on the current screen | Select text with the outer tmux copy mode |
| Wheel up over a Codex pane or press `prefix + [` | Open conversation history above the composer |
| Wheel up or down | Move one row per event by default |
| `?` then a query and Enter (vi mode) | Search backwards |
| Drag in history, or select and press `y` or Enter | Copy the selection to the outer tmux buffer and close |
| `q`, or scroll back to the bottom before selecting | Return to Codex |

## Install

Requires tmux 3.4+, Python 3.9+, `ps`, and a local fullscreen Codex CLI on macOS or Linux. The history reader depends on the local thread and event formats used by Codex 0.179–0.180.

With [TPM](https://github.com/tmux-plugins/tpm), put these lines in `~/.tmux.conf` after plugins that bind the mouse and before TPM initialization. Reload the config and press **prefix + I** (uppercase i).

```tmux
set -g mouse on
set -g @plugin 'yayoi111/tmux-native-scroll'
```

<details>
<summary>Manual installation</summary>

```sh
git clone https://github.com/yayoi111/tmux-native-scroll.git ~/.tmux/tmux-native-scroll
```

Add the following to the end of `~/.tmux.conf`, then run `tmux source-file ~/.tmux.conf`.

```tmux
set -g mouse on
run-shell '~/.tmux/tmux-native-scroll/native-scroll.tmux'
```

</details>

## Settings

Run these in a shell. To persist a setting, put the corresponding `set -g` line in `~/.tmux.conf`.

```sh
tmux set -g @native-scroll-codex off  # Give the mouse back to Codex
tmux set -g @native-scroll-codex on   # Let tmux handle it (default)
tmux set -g @native-scroll-lines 2    # Rows per tick on next open, 1–9 (default 1)
```

Optionally source `scroll.sh` from the plugin directory in interactive Bash or Zsh for `tmux-scroll status`, `tmux-scroll on` and `tmux-scroll off`.

**Upgrading from v0.1** — This version targets Codex only. Open a new shell to drop the old shell wrappers, or use `command codex` for one launch. Existing inline sessions keep their display mode. Earlier global wheel bindings can remain in a running tmux server until you restore your own bindings or start a fresh server.

## How it works

- In a fullscreen `codex` pane tmux intercepts the wheel and ordinary mouse clicks and drags before they reach Codex. The CLI can still report mouse tracking as enabled. Inline Codex, other programs and disabled panes use the previous bindings.
- A fullscreen app's earlier messages may be absent from tmux scrollback. The reader opens a borderless popup with a private tmux copy mode. It honors vi/emacs mode and uses its own bindings. The view is a **snapshot**. While open it takes keyboard input and pauses client redraws. Codex keeps running. Close and reopen to refresh.
- The reader checks the local foreground process, then matches the working directory and pane title to one named conversation in `$CODEX_HOME/state_*.sqlite` (default `~/.codex`). If the match fails, use `/rename` to give the conversation a unique name and keep the standard title. `prefix + [` falls back to selecting the current screen. A remote Codex process across an SSH boundary needs the plugin on the remote tmux server.
- Only user and assistant text from the matching `sessions/` journal is shown. Tool output, images, and live streaming text can be missing. The reader scans the last 64 MiB and keeps roughly 2 MiB of messages with up to 50,000 scrollback rows. Conversation text goes over stdin to a temporary tmux server. The plugin creates no transcript file and makes no network requests.
- Only selected text returns to the host tmux buffer. The reader honors `set-clipboard` and supports the literal `copy-command` settings `pbcopy` and `wl-copy`. Normal paste bindings stay in place.

## Development

Run `make lint test` with Bash, Zsh, ShellCheck, a C compiler and the runtime dependencies. Tests drive a real tmux client in a disposable pseudo-terminal with a simulated Codex process and synthetic conversations.
