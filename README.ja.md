# tmux-native-scroll

[English](README.md) · [MIT](LICENSE) · [テスト](https://github.com/yayoi111/tmux-native-scroll/actions/workflows/test.yml)

**全画面の Codex CLI で、会話はそのままスクロール、選択とコピーは tmux で。** 書きかけの入力欄や文字の装飾を保ったまま、過去の会話をたどれます。生成中の表示も更新されます。

| 操作 | 初期設定での動作 |
| --- | --- |
| 会話や入力欄の上でホイールを上下 | ポインタ下の Codex ペインで会話をスクロール |
| ドラッグ、ダブルクリック、トリプルクリック | tmux で範囲、単語、行を選択してコピー |
| `prefix + [` | 通常の tmux の割り当てを維持。標準では今の画面のコピーモード |

**会話をたどるにはそのままホイールを回してください。** コピーモードに入っていても、選択を始める前なら最初のホイール操作で Codex の会話に戻ります。範囲選択中は位置を固定し、上端までドラッグしても Codex 起動前のシェル履歴が選択に混ざるのを防ぎます。先に読みたい箇所までスクロールしてから選択してください。

初期設定の `live` では、上下のホイールだけを Codex に渡します。通常のクリックとドラッグは tmux で処理します。スクロール中に別画面を開いたり、会話ログを読み直したり、外部コマンドを起動したりしません。起動済みの全画面 Codex にも反映されます。インライン表示や他のアプリでは元のキー設定を使います。

Codex は入力欄の上でホイールを回しても会話が動かないことがあります。SGR 形式のマウス入力が有効な場合、ペイン下部 8 行のホイール操作は、標準レイアウトで会話本文がある位置（左から 4 列目、上から 3 行目）に送ります。長い複数行の下書きやサイドバーの配置によっては、この範囲が合わないことがあります。

## インストール

tmux 3.4 以降、Python 3.9 以降、マウスでスクロールできる全画面の Codex CLI が必要です。macOS の Codex 0.180 で動作確認しました。オプションの履歴表示には `ps` と Codex 0.179〜0.180 のローカル保存形式も必要です。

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
tmux set -g @native-scroll-wheel live    # 今の画面でスクロールし、tmux でコピー（初期値）
tmux set -g @native-scroll-wheel reader  # v0.2 の履歴画面と tmux 検索
tmux set -g @native-scroll-lines 2       # reader の移動行数（1〜9、初期値 1）
tmux set -g @native-scroll-codex off     # 元のマウスとキー設定に戻す
tmux set -g @native-scroll-codex on      # 選択中のモードを再び有効にする（初期値）
```

対話型の Bash / Zsh でプラグイン内の `scroll.sh` を source すると、`tmux-scroll live`、`tmux-scroll reader`、`tmux-scroll on`、`tmux-scroll off`、`tmux-scroll status` も使えます。

**v0.2 からの更新** — プラグインを一度読み込み直してください。`live` の移動速度は Codex 側の設定に従います。以前の動作を使いたい場合は `reader` を指定してください。

**v0.1 からの更新** — 今回から Codex 専用です。旧版のシェル関数が残っていれば新しいシェルを開くか、`command codex` で起動してください。起動済みのインライン表示はそのままです。旧版の全ペイン向けホイール設定が既存の tmux サーバーに残る場合は、元のキー設定を読み込むか、新しいサーバーでお試しください。

## オプションの履歴表示

`reader` では、上スクロールまたは `prefix + [` で入力欄の上に履歴画面を開きます。vi モードでは `?` → 検索語 → Enter で過去の会話を検索できます。ドラッグ、または範囲選択後に `y` か Enter でコピー、`q` で Codex に戻ります。以下はこのモードだけの仕様です。

- 全画面では過去の会話が tmux のスクロールバックに残らないことがあります。そこで入力欄の上に枠なしのポップアップを開き、一時的な tmux のコピーモードで履歴を表示します。vi / emacs の設定を引き継ぎ、キー割り当てには専用の設定を使います。
- 履歴は**開いた時点の内容**です。開いている間はキー入力が履歴画面に届き、元の画面の再描画は止まります。Codex の処理は続くので、最新の内容を見るには一度閉じて開き直してください。
- ローカルのプロセスを確認し、作業ディレクトリとペインのタイトルから `$CODEX_HOME/state_*.sqlite`（既定は `~/.codex` 配下）の会話を特定します。特定できないときは `/rename` で固有の名前を付け、標準のタイトル表示を使ってください。その場合も `prefix + [` で今見えている画面を選択できます。SSH の場合は Codex と同じホストの tmux に導入してください。
- 対象の `sessions/` 内のログからユーザーと Codex の本文を表示します。ツール出力、画像、生成途中の文章は表示されないことがあります。末尾 64 MiB を読み、直近の本文約 2 MiB、スクロールバック最大 50,000 行を扱います。本文は一時的な tmux サーバーの標準入力に渡します。プラグインは会話の複製をファイルに保存せず、外部にも送信しません。
- 選択した文字だけを元の tmux バッファに戻します。履歴画面は `set-clipboard` の設定に従い、`copy-command` が `pbcopy` または `wl-copy` の場合にも対応します。貼り付けのキー設定は変わりません。

## 開発

実行時の依存に加えて Bash、Zsh、ShellCheck、C コンパイラを用意し、`make lint test` を実行します。テスト用の疑似端末と模擬 Codex、架空の会話データを使い、実際の tmux クライアントにマウス操作とキー入力を送ります。
