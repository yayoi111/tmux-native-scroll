# tmux-native-scroll

[日本語](README.ja.md) · [MIT](LICENSE) · [Tests](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

**Scroll in fullscreen Codex CLI and copy with tmux.** The wheel moves the conversation in place. Your draft, formatting and live updates stay visible. Drag over text to select and copy it using your existing tmux settings.

| Action | Default behavior |
| --- | --- |
| Wheel over the conversation or prompt | Scroll the conversation in the Codex pane under the pointer |
| Drag, double-click or triple-click | Select text, a word or a line in tmux |
| `prefix + [` | Keep your usual tmux binding, normally copy mode on the current screen |

**Scroll first, then select.** If you entered copy mode without starting a selection, the first wheel event exits copy mode and scrolls the live conversation. A selection holds its position. Dragging to the top of the pane keeps earlier shell output out of the selection.

Live scrolling forwards only vertical wheel events from these bindings. Ordinary clicks and drags stay in tmux. Live mode opens no popup, reads no session log and starts no process per wheel event. It also works with already running fullscreen Codex panes. Inline Codex and other applications retain their previous bindings.

Codex may ignore wheel events over the composer. With SGR mouse reporting enabled, the plugin sends wheel events from the bottom eight rows to the conversation at column 4, row 3. This assumes a standard Codex layout. Very tall drafts and custom sidebars may place the conversation elsewhere.

## Install

Requires tmux 3.4+, Python 3.9+ and fullscreen Codex CLI with mouse scrolling. Tested with Codex 0.180 on macOS. The optional history reader also requires `ps` and the local thread and event formats used by Codex 0.179–0.180.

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
tmux set -g @native-scroll-wheel live    # In-place Codex scrolling and tmux copy (default)
tmux set -g @native-scroll-wheel reader  # v0.2 history popup and tmux search
tmux set -g @native-scroll-lines 2       # Reader only, 1–9 rows per tick (default 1)
tmux set -g @native-scroll-codex off     # Restore previous mouse and key bindings
tmux set -g @native-scroll-codex on      # Re-enable the selected mode (default)
```

Optionally source `scroll.sh` from the plugin directory in interactive Bash or Zsh. Use `tmux-scroll live`, `tmux-scroll reader`, `tmux-scroll on`, `tmux-scroll off` or `tmux-scroll status`.

**Upgrading from v0.2** — Reload the plugin once. Codex controls the live scroll speed. Choose `reader` to keep the previous behavior.

**Upgrading from v0.1** — This version targets Codex only. Open a new shell to drop the old shell wrappers, or use `command codex` for one launch. Existing inline sessions keep their display mode. Earlier global wheel bindings can remain in a running tmux server until you restore your own bindings or start a fresh server.

## Optional history reader

In `reader` mode, wheel up or press `prefix + [` to open the conversation above the prompt. In vi mode, press `?`, type a query and press Enter to search backwards. Drag or select text and press `y` or Enter to copy. Press `q` to return to Codex. These details apply only to the reader.

- A fullscreen app's earlier messages may be absent from tmux scrollback. The reader opens a borderless popup with a private tmux copy mode. It honors vi/emacs mode and uses its own bindings. The view is a **snapshot**. While open it takes keyboard input and pauses client redraws. Codex keeps running. Close and reopen to refresh.
- The reader checks the local foreground process, then matches the working directory and pane title to one named conversation in `$CODEX_HOME/state_*.sqlite` (default `~/.codex`). If the match fails, use `/rename` to give the conversation a unique name and keep the standard title. `prefix + [` falls back to selecting the current screen. A remote Codex process across an SSH boundary needs the plugin on the remote tmux server.
- Only user and assistant text from the matching `sessions/` journal is shown. Tool output, images, and live streaming text can be missing. The reader scans the last 64 MiB and keeps roughly 2 MiB of messages with up to 50,000 scrollback rows. Conversation text goes over stdin to a temporary tmux server. The plugin creates no transcript file and makes no network requests.
- Only selected text returns to the host tmux buffer. The reader honors `set-clipboard` and supports the literal `copy-command` settings `pbcopy` and `wl-copy`. Normal paste bindings stay in place.

## Development

Run `make lint test` with Bash, Zsh, ShellCheck, a C compiler and the runtime dependencies. Tests drive a real tmux client in a disposable pseudo-terminal with a simulated Codex process and synthetic conversations.
