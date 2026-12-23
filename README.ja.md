# tmux-native-scroll

[English](README.md) · [MIT ライセンス](LICENSE) · [テスト](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

ホイールの最初の1回から、tmux の履歴を1行ずつスクロールできます。分割した別のペインにポインターを移してスクロールしても、キーボードの入力先は変わりません。

| 上方向の入力回数 | 1回 | 2回 | 3回 | 4回 |
| --- | ---: | ---: | ---: | ---: |
| tmux 3.6b の標準設定で移動した行数 | 0 | 5 | 10 | 15 |
| tmux-native-scroll で移動した行数 | 1 | 2 | 3 | 4 |

最初の入力でコピーモードに入ると同時に、画面が動きます。最下部まで戻すと、そのまま入力を再開できます。スクロール処理は tmux 内で完結し、常駐プロセスやタイマーは使いません。慣性は端末側の入力に従い、画面は行単位で動きます。

## インストール

**tmux 3.4 以上**と、ホイール入力を送れる端末が必要です。vi と emacs の両方のコピーモードに対応しています。

[TPM](https://github.com/tmux-plugins/tpm) を使う場合、`~/.tmux.conf` の TPM 初期化行より前に以下を追加します。ホイールを割り当てる他のプラグインがあれば、その後に置いてください。

```tmux
set -g mouse on
set -g @plugin 'yayoi111/tmux-native-scroll'
```

設定を再読み込みし、**prefix → I**（大文字のアイ）でインストールします。

<details>
<summary>手動でインストールする場合</summary>

```sh
git clone https://github.com/yayoi111/tmux-native-scroll.git ~/.tmux/tmux-native-scroll
```

`~/.tmux.conf` の末尾に以下を追加します。

```tmux
set -g mouse on
source-file ~/.tmux/tmux-native-scroll/scroll.conf
```

シェルで `tmux source-file ~/.tmux.conf` を実行すると、その場でホイール設定が反映されます。

</details>

## スクロールの調整

シェルで `tmux set -g @native-scroll-lines 2` を実行すると、次の入力から2行ずつ動きます。好みの値を `~/.tmux.conf` に保存できます。

```tmux
set -g @native-scroll-lines 1
```

トラックパッドで細かく動かすなら **1**、ホイールなら **2〜3**、tmux 標準の移動幅なら **5** が目安です。1〜9 の整数を指定でき、未設定や無効な値では1行になります。

## Codex と Claude Code で使う場合

全画面アプリの内部だけに保存された履歴は、tmux からは検索できません。次のように起動すると、会話を端末に出力して tmux の履歴に残せます。

```sh
codex --no-alt-screen
CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1 claude
```

tmux 内の対話型 Bash または Zsh で自動適用するには、インストール先に合わせて以下のどちらか1行を `~/.bashrc` または `~/.zshrc` に追加します。

```sh
# TPM の場合
source ~/.tmux/plugins/tmux-native-scroll/scroll.sh
# 手動インストールの場合はこちらを有効にする
# source ~/.tmux/tmux-native-scroll/scroll.sh
```

新しいペインで普段どおり `codex` や `claude` を起動します。起動中のアプリの表示方式は変わりません。会話を続けるには、作業の区切りで終了してから同じプロジェクトで `codex resume` または `claude --resume` を実行してください。過去の会話はアプリが再表示した範囲で履歴に残ります。

- `tmux-scroll` で各ペインの状態を確認できます。`wheel=tmux  alt=0` が通常画面での目印です。
- 1回だけ元のアプリ設定で起動するには `command codex` または `command claude` を使います。
- 既存のエイリアスや関数を優先します。非対話シェルと tmux の外には適用しません。
- [Codex の全画面専用機能](https://github.com/openai/codex/discussions/49129)は通常画面では利用できません。[Claude Code のバックグラウンドセッションへの接続](https://code.claude.com/docs/en/fullscreen)は常に全画面です。

## 動作と制限

- マウス入力を要求するアプリにはホイールを渡します。それ以外では全画面中でも [tmux 3.5a](https://github.com/tmux/tmux/blob/3.5a/key-bindings.c#L425) と同じように既存の履歴を読めます。履歴がないペインでは入力を妨げません。
- ホイールでコピーモードに入り、スクロールだけをした場合は最下部で自動的に抜けます。選択や検索の後はキャンセルキー（vi モードなら `q`）で抜けます。
- `root` の `WheelUpPane` と、`copy-mode`・`copy-mode-vi` の上下ホイール割り当てを変更します。キーボード、クリップボード、ドラッグ、履歴上限の設定は維持します。
- 取り外すにはプラグインと読み込み行を削除し、新しいシェルを開きます。既存の tmux サーバーでは以前の割り当てを再設定するまで変更が残ります。

## 開発

Python 3.9 以上、tmux、Bash、Zsh があれば `make test` で検証できます。専用の tmux サーバーにホイール入力を送り、CLI の呼び出しにはテスト用のコマンドを使います。`make lint` には ShellCheck も必要です。
