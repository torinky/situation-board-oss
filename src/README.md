# src

実装はフェーズ1から始める。ここには予定するモジュールと責務だけを置く。
コードを書くときに、この構成と `docs/architecture.md` の契約を合わせる。

## 構成

```
src/situation_board/
  __init__.py
  main.py            # エントリポイント。サーバを起動する
  install.py         # zip の検証、展開、current.txt の切り替え
  config.py          # 設定の読み込みと優先順位
  db.py              # SQLite の接続、WAL、マイグレーション
  model.py           # Record / Diff / WorkItem / Digest のデータクラス
  crawl.py           # 取得のオーケストレーション。別プロセスで動く
  build.py           # 差分、優先度、分類、分割、要約、data.json の生成
  classify.py        # メールと外部課題の分類
  split.py           # チェーンメールの分割候補
  digest.py          # 1日要約、1週間要約
  workflow.py        # 作業単位、紐づけ、ローカル状態
  work_items.py      # 外部チケットへの注釈。ローカル番号は持たない
  drafts.py          # 返信下書きの保存。外部番号が必須
  open_mail.py       # Outlook の該当アイテムを開く。別プロセス
  open_draft.py      # Outlook の下書き作成。デモ後。別プロセス
  open_issue.py      # 外部チケットの新規作成画面を開く。作成はしない
  server.py          # ローカル HTTP サーバ。画面と API
  update.py          # 更新の確認、展開、切り替え、ロールバック。デモ後
  selftest.py        # ネットワークと Outlook を使わない自己検査
  connectors/
    base.py          # fetch / normalize / open_target の契約
    outlook.py       # Outlook のアダプタ
    outlook_com.py   # COM の薄いラッパー。outlook_mcp を参考にする
    redmine.py       # Redmine の読み取り
    gitlab.py        # GitLab の読み取り
    external_app.py  # デモ後
  ai/
    client.py        # OpenAI 互換 API のクライアント
    classify.py      # 分類のプロンプト、JSON スキーマ、検証
    split.py         # 分割候補のプロンプト、JSON スキーマ、検証
    digest.py        # 1日/1週間要約のプロンプト、JSON スキーマ、検証
    annotate.py      # 差分の注釈
    draft.py         # 返信下書き。デモ後
  render/
    render.py        # data.json から index.html を作る
    templates/
  migrations/
    0001_initial.sql
```

## 依存

- Python 標準ライブラリ。
- `pywin32`（Outlook COM）。
- `outlook_mcp` 0.1.1（再利用する場合）。
- それ以外は、リリースに同梱する場合だけ追加する。
- Web フレームワーク、ORM、テンプレートエンジンは入れない。

## やってはいけないこと

- サーバプロセスから COM を呼ぶ。
- 取得プロセスから `data.json` を書く。
- 描画から SQLite を直接読む。
- AI から元データを書き換える。
- 外部チケットを作成、更新、コメントする。
- ローカルのチケット番号を採番する。
- 会社固有の値をコードに埋め込む。
- 実データを fixture に使う。
