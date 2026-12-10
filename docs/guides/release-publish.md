---
status: active
type: guide
owner: torinky
updated: 2026-12-08
applies_to: v0.1.72
supersedes: []
superseded_by: null
---

# 公開リポジトリへの同期と Release

> 対象: 公開物を作る開発者
> 配布 zip の作り方は [release.md](release.md) を正本とする。

## 1. バージョンタグと公開同期

公開リポジトリへの同期は、`v*` のタグを push したときに行う。
通常の `main` への push では同期しない。

1. `src/situation_board/__init__.py` の `__version__` を上げる。
2. テストとパッケージを作る。
3. 版数とタグが合うことを確認する。

   ```bat
   python scripts\check_release_tag.py --tag v0.1.50
   ```

4. 変更を `main` へコミットして push する。
5. annotated tag を作り、push する。

   ```bat
   git tag -a v0.1.50 -m "SituationBoard 0.1.50"
   git push origin v0.1.50
   ```

6. Public sync の実行結果を確認する。
   `PUBLIC_SYNC_ENABLED=true` のときだけ公開 `main` が進む。
   先頭コミットが
   `chore(sync): mirror private v0.1.50 [private-ref: <SHA>]`
   になっていればよい。
7. 同期に失敗したときは、タグを打ち直さず、原因を直して
   `workflow_dispatch` の `apply=true` で回復する。

`sync` ジョブは `secrets.PUBLIC_REPO_TOKEN` を使う。未設定なら `Check token` で止まる。
トークンは公開リポジトリの `contents: write` だけを持つものを置く。
値は表示しない。作成者と作成日は開発側の記録に残す。

private のタグは公開リポジトリへ push しない。
公開側のタグと Release は、同期後の公開 `main` から別に作る。
同じ版数のタグを打ち直さない。
修正は版数を上げ、新しいタグで行う。

## 2. 公開リポジトリの Release

公開リポジトリの `v<版数>` タグを push すると、`.github/workflows/release.yml` が動く。
Windows ランナーで `client-setup` と `standalone` を作り、下書きの Release に添付する。
Release は自動で公開しない。添付物を確認してから公開する。

1. 公開 `main` が同期コミットになっていることを確認する。
2. 公開 `main` のコミットに `v<版数>` のタグを作り、push する。

   ```bash
   git tag -a v0.1.50 -m "SituationBoard 0.1.50" <公開 main のコミット>
   git push origin v0.1.50
   ```

3. Actions の `Release` が成功し、下書きができたことを確認する。
4. `latest.json`、2つの zip、2つの `.sha256` を確認してから公開する。
5. 失敗したときは Release を消さず、ログを残して版数を上げ直す。

このワークフローは公開リポジトリでだけ動く。
私有リポジトリのタグでは何もしない。
公開ツリーには `docs/retrospectives/` を置かないため、Release のパッケージ作成では
`-SkipRetrospective` を付ける。テスト、UI テキスト、ドキュメント検査は省略しない。
Release の作成に `contents: write` を使う。
公開リポジトリの Actions の権限が読み取りだけなら、Release の作成で止まる。

## 3. Actions で同期できないとき

公開リポジトリの Actions が課金や権限で動かない間は、手元から同じ形で同期する。
`PUBLIC_SYNC_ENABLED` は `false` のままにする。

1. 公開リポジトリを浅く clone する。

   ```bash
   gh repo clone torinky/situation-board-oss /tmp/public
   ```

2. 私有リポジトリで、公開スコープを適用する。`--private-ref` は同期元の commit にする。

   ```bash
   python scripts/public_sync.py --apply --public-dir /tmp/public --private-ref <SHA>
   ```

3. 追加・更新・削除の件数が `--check` の分類と合うことを確認してから、公開 clone でコミットする。
   作者は `github-actions[bot]` にそろえる。

   ```bash
   cd /tmp/public
   git add -A
   git -c user.name='github-actions[bot]' \
       -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
       commit -m "chore(sync): mirror private main [private-ref: <SHA>]"
   git push origin HEAD:main
   ```

4. 公開 `main` のコミットにタグを作り、Release を作る（2 章と同じ）。

この経路は Actions の記録を残さない。実行した日時、件数、`[private-ref:]` を開発側の記録に書く。

## 4. 配布 zip の置き場所

配布 zip は Release の添付に置き、公開ツリーには入れない。
添付は client-setup と standalone の zip、それぞれの `.sha256` の 4 つにする。
Release の Actions が動かない間は、手元の `gh` で作る。

Release の本文は `docs/releases/v<版>.md` を正とする。
`gh` に渡す直前に、本文をその場で書かない。

```bash
python scripts/check_release_notes.py
python scripts/check_release_notes.py --body docs/releases/v0.1.72.md --output "$TEMP/notes.md"
gh release create v0.1.72 --repo torinky/situation-board-oss \
  --title 0.1.72 --notes-file "$TEMP/notes.md" --latest \
  dist/situation-board-0.1.72-client-setup.zip \
  dist/situation-board-0.1.72-client-setup.sha256 \
  dist/situation-board-0.1.72-standalone.zip \
  dist/situation-board-0.1.72-standalone.sha256
```

`--output` を使い、シェルのリダイレクトで本文を書かない。
Windows PowerShell 5.1 の `>` は UTF-16 で書き、`gh` に渡すと本文が壊れる。

`check_release_notes.py` は、ファイル名と `version` の一致、`CHANGELOG.md` に版があること、用語、BOM を見る。
本文を直したら Release も `gh release edit v0.1.72 --notes-file "$TEMP/notes.md"` で更新する。

ツリーに置かない理由は、履歴が版ごとに約 20MB 増えることと、zip の差分をレビューできないことである。

manifest の署名はまだ付けない。
SHA-256 は改変の検出に使うが、配布元のなりすましは防がない。
Windows 実機での導入確認は、Release の作成とは別に行う。
