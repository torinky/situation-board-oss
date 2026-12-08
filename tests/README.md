# tests

## 方針

- 実データを使わない。`fixtures/` の匿名データだけで回す。
- リポジトリ内の `site/config.json` を読まない。設定が必要なテストは `config/config.example.json` を明示して読む。
- Outlook がない環境でも通る。
- Windows 実機でしか確認できないものは、手順として分ける。
- 会社名、URL、メールアドレス、件名がテストに入っていないか grep する。
- サーバの API を叩くテストは、共通の `get` / `post` ヘルパーで `X-SituationBoard-Token` を付ける。認証の確認だけ生の HTTP を使う。

## テストの層

| 層 | 対象 | 実行環境 |
|---|---|---|
| 単体 | 件名の正規化、スレッド化、差分ルール、優先度、外部番号の解析 | どこでも |
| 契約 | `view.json`（schema_version 19）のスキーマ | どこでも |
| 描画 | HTML のエスケープ、パネルの順序、`as of` の表示 | どこでも |
| UI テキスト | 日本語のボタン、エラー、直訳風、表記 | どこでも |
| AI | 分類、分割候補、1日/1週間要約の JSON 検証、再試行、フォールバック | モック |
| 更新 | マニフェストの検証、ハッシュ、展開、ロールバック | どこでも（zip 操作） |
| 実機 | COM、Outlook で開く、Object Model Guard | Windows |
| 受入 | 5日構築 + 1週間試用、成功基準 | 利用者のPC |

## 単体テストの例

- `Re:`, `RE:`, `Fwd:`, `AW:` を除去する。
- 同じ `ConversationID` のメールが1スレッドになる。
- `ConversationID` がない場合、正規化件名と関係者でまとまる。
- 最後が相手で、自分が To にいる場合、`needs_reply` になる。
- 最後が自分で、3日返信がない場合、`waiting` になる。
- 期限が今日以前のフラグは、`deadline` になる。
- 新着メッセージがないスレッドは、差分にならない。
- 機密区分が Private のメールは、対象外になる。
- `REDMINE-12345`、`GITLAB-45`、`[#12345]` を外部番号として拾う。
- ローカルの `SB-` 番号は発行しない。`work_item` の内部 ID を画面に出さない。
- 分類、分割候補、1日/1週間要約の JSON がスキーマを通る。
- AI が失敗したとき、決定的な分類と要約に落ちる。

## 描画テストの例

- 件名に `<script>alert(1)</script>` を入れても、実行されない。
- `as_of` と `generated_at` が表示される。
- 取得に失敗したソースは `—` と `error` で表示される。
- AI がない場合、`AI: unavailable` が出る。
- パネルが空のとき、0 ではなく `—` を出す。

## 実機テストの手順

`docs/reference/sources/email.md` の「実機テスト」と
`docs/guides/release.md` の「テスト」に従う。
結果は日付と環境の種類だけを記録し、実データは書かない。

## 実行

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
python3 scripts/docs_check.py
```

`unittest` は、ネットワーク、Outlook、共有フォルダを使わない。
配布 zip の展開前検査は `python3 scripts/package.py` が行う。
