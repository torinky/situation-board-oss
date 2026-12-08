---
status: active
type: guide
owner: torinky
updated: 2026-12-06
applies_to: v0.1.50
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
Release の作成に `contents: write` を使う。
公開リポジトリの Actions の権限が読み取りだけなら、Release の作成で止まる。

manifest の署名はまだ付けない。
SHA-256 は改変の検出に使うが、配布元のなりすましは防がない。
Windows 実機での導入確認は、Release の作成とは別に行う。
