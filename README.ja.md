# tmux-native-scroll

[English](README.md) · [MIT](LICENSE) · [テスト](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

**Codex CLI を全画面のまま、tmux の操作で選択・スクロールできます。** 今見えている文字はそのままドラッグでコピー。上にスクロールすると、書きかけの入力欄を下に残して会話履歴を表示します。起動済みのローカル Codex でも使えます。

| 操作 | 動作 |
| --- | --- |
| 今の画面でドラッグ | いつもの tmux のコピーモードで選択 |
| Codex ペイン上で上スクロール、または `prefix + [` | 入力欄の上に会話履歴を開く |
| ホイールを上下 | 初期設定ではイベントごとに 1 行移動 |
| vi モードで `?` → 検索語 → Enter | 古いメッセージに向かって検索 |
| 履歴をドラッグ、または範囲選択して `y` か Enter | 選択した文字を元の tmux バッファにコピーして閉じる |
| `q`、または選択前に一番下までスクロール | Codex に戻る |

## インストール

macOS または Linux で tmux 3.4 以降、Python 3.9 以降、`ps`、全画面で動作するローカルの Codex CLI が必要です。履歴表示は Codex 0.179〜0.180 のローカル保存形式に依存します。

[TPM](https://github.com/tmux-plugins/tpm) を使う場合、`~/.tmux.conf` のマウスを設定する他のプラグインの後、TPM の初期化行より前に次の 2 行を追加します。設定を再読込して **prefix + I**（大文字の i）を押します。

```tmux
set -g mouse on
set -g @plugin 'yayoi111/tmux-native-scroll'
```

<details>
<summary>手動インストール</summary>

```sh
git clone https://github.com/yayoi111/tmux-native-scroll.git ~/.tmux/tmux-native-scroll
```

次の 2 行を `~/.tmux.conf` の末尾に追加し、`tmux source-file ~/.tmux.conf` を実行します。

```tmux
set -g mouse on
run-shell '~/.tmux/tmux-native-scroll/native-scroll.tmux'
```

</details>

## 設定

シェルから切り替えられます。設定を保存するには `set -g` 以降を `~/.tmux.conf` に記載してください。

```sh
tmux set -g @native-scroll-codex off  # マウス操作を Codex に戻す
tmux set -g @native-scroll-codex on   # tmux で操作する（初期値）
tmux set -g @native-scroll-lines 2    # 次回から 2 行ずつ移動（1〜9、初期値 1）
```

対話型の Bash / Zsh でプラグイン内の `scroll.sh` を source すると、`tmux-scroll status`、`tmux-scroll on`、`tmux-scroll off` も使えます。

**v0.1 からの更新** — 今回から Codex 専用です。旧版のシェル関数が残っていれば新しいシェルを開くか、`command codex` で起動してください。起動済みのインライン表示はそのままです。旧版の全ペイン向けホイール設定が既存の tmux サーバーに残る場合は、元のキー設定を読み込むか、新しいサーバーでお試しください。

## 仕組みと制約

- 全画面の `codex` ペインでは、通常のクリック、ドラッグ、ホイールを tmux が先に受け取ります。Codex のマウス追跡フラグは有効のままです。インラインの Codex、他のアプリ、機能をオフにした場合は、従来の割り当てを使います。
- 全画面では過去の会話が tmux のスクロールバックに残らないことがあります。そこで入力欄の上に枠なしのポップアップを開き、一時的な tmux のコピーモードで履歴を表示します。vi / emacs の設定を引き継ぎ、キー割り当てには専用の設定を使います。
- 履歴は**開いた時点の内容**です。開いている間はキー入力が履歴画面に届き、元の画面の再描画は止まります。Codex の処理は続くので、最新の内容を見るには一度閉じて開き直してください。
- ローカルのプロセスを確認し、作業ディレクトリとペインのタイトルから `$CODEX_HOME/state_*.sqlite`（既定は `~/.codex` 配下）の会話を特定します。特定できないときは `/rename` で固有の名前を付け、標準のタイトル表示を使ってください。その場合も `prefix + [` で今見えている画面を選択できます。SSH の場合は Codex と同じホストの tmux に導入してください。
- 対象の `sessions/` 内のログからユーザーと Codex の本文を表示します。ツール出力、画像、生成途中の文章は表示されないことがあります。末尾 64 MiB を読み、直近の本文約 2 MiB、スクロールバック最大 50,000 行を扱います。本文は一時的な tmux サーバーの標準入力に渡します。プラグインは会話の複製をファイルに保存せず、外部にも送信しません。
- 選択した文字だけを元の tmux バッファに戻します。履歴画面は `set-clipboard` の設定に従い、`copy-command` が `pbcopy` または `wl-copy` の場合にも対応します。貼り付けのキー設定は変わりません。

## 開発

実行時の依存に加えて Bash、Zsh、ShellCheck、C コンパイラを用意し、`make lint test` を実行します。テスト用の疑似端末と模擬 Codex、架空の会話データを使い、実際の tmux クライアントにマウス操作とキー入力を送ります。
