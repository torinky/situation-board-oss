# コントリビューション

SituationBoard への変更を歓迎します。
小さな修正は pull request で構いません。
大きな変更は、先に issue で目的と範囲を共有してください。

## 読む順

1. `README.md`
2. `docs/design-decisions.md`
3. `docs/architecture.md`
4. `docs/overview.md`

仕様と操作の最新断面は `docs/reference/` と `docs/guides/` にあります。
個別の決定経緯、計画、振り返り、調査は公開しません。

## 開発環境

Python 3.10 以上を使います。
実行に追加の依存はありません。
Windows の Outlook 連携だけは `pywin32` を使います。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/docs_check.py
```

Windows のコマンドプロンプトでは、次のように読み替えます。

```bat
set PYTHONPATH=src
python -m unittest discover -s tests
```

任意で ruff を使います。
行の長さは 100 文字です。

```bash
python3 -m pip install ruff
ruff check .
```

## 守ること

### 実データを置かない

テスト、fixture、issue、pull request、コミットメッセージに、次の値を置かないでください。

- 会社名、組織名、ホスト名、テナント ID、実パス、ユーザー名
- メールアドレス、実在の人名、件名、本文、添付、スクリーンショット
- API キー、パスワード、証明書、トークン、Cookie

fixture では、人名を「顧客A」「部下B」「上長C」にし、ドメインを `example.invalid` にします。
チケット番号は `REDMINE-10001` から `REDMINE-10099` の範囲を使います。

### 情報源は読み取り専用

メール、予定、外部チケットは読むだけにします。
送信、削除、移動、外部チケットの作成、更新、コメントを実装しないでください。
返信は下書きまでです。
予定の作成、変更、削除、招待、承諾、辞退もしません。

### AI に実行させない

AI は分類、分割候補、要約、注釈、期限の候補、下書きだけを担当します。
取得、保存、外部チケットの作成、状態の確定、実行はコードが行います。
AI がないときは、決定的なルールだけで動くようにします。

### 取得できない値を偽らない

`—`、`unknown`、`0` を区別します。
古い値には `as of` を付けます。

## 変更の進め方

1. issue で目的と受け入れ条件を決める。
2. 仕事の流れを変えるときは `docs/workflow.md` を先に更新する。
3. データ契約を変えるときは `docs/reference/data-model.md` を先に更新する。
4. 設計判断が変わるときは `docs/design-decisions.md` を更新する。
5. 変更を小さく保ち、テストを添える。
6. テスト、モック検査、文書検査を通す。
7. 実データ、秘密、会社固有の値が差分に入っていないか確認する。

## コミットと pull request

- 変更の理由を1文で書く。
- テストと検査の結果を pull request に書く。
- 実データ、件名、本文、宛先、秘密をコミットメッセージにも書かない。
- 公開リポジトリでは、GitHub の noreply アドレスを author に使う。
- 破壊的な変更は、先に issue で合意する。

## ライセンス

Apache-2.0 と MIT のデュアルライセンスです。
貢献は同じ条件で受け入れます。
第三者のコードやスキルを加えるときは、出典とライセンスを `THIRD_PARTY_NOTICES.md` に書いてください。

## セキュリティと行動規範

脆弱性は公開 issue に書かず、`SECURITY.md` の手順で知らせてください。
参加者は `CODE_OF_CONDUCT.md` に従ってください。
