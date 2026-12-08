---
status: active
type: reference
owner: torinky
updated: 2026-11-29
applies_to: v0.1.47
supersedes: []
superseded_by: null
---

# 品質と安全性の確認

ライセンス、依存、脆弱性、秘密の混入を、どこで確認できるかをまとめる。
現在の状態と確認する手順だけを書き、決定の経緯は置かない。

## 1. 確認する項目

| 項目 | 何を見るか | 正本 |
|---|---|---|
| ライセンス | アプリのライセンスと同梱物の通知 | `LICENSE-APACHE`、`LICENSE-MIT`、`THIRD_PARTY_NOTICES.md` |
| 依存 | 実行時に使うパッケージ | `pyproject.toml` の `dependencies` |
| 脆弱性 | コードの指摘と依存の既知の脆弱性 | Security タブ（Code scanning、Dependabot） |
| 秘密 | トークン、鍵、パスワードの混入 | Security タブ（Secret scanning） |
| 供給元 | ワークフローと依存の健全性 | Security タブ（Scorecard） |
| 動作 | テストと検査 | Actions の CI |

## 2. GitHub で見る場所

Security タブ:

- Code scanning: CodeQL が Python と Actions を解析する。指摘はアラートとして残る。
  Scorecard の結果も同じ画面に入る。ルール ID が `PinnedDependenciesID` や `TokenPermissionsID` のものは、コードの欠陥ではなくリポジトリの運用に関する指摘である。
  誤検知として閉じたアラートは「Closed」に理由付きで残る。理由は監査のために消さない。
- Dependabot alerts: 依存の既知の脆弱性を検出する。
- Secret scanning: リポジトリへの秘密の push を検出する。push protection も有効にする。
- Scorecard: OpenSSF Scorecard のスコアを表示する。週1回と `main` への push で更新する。個別の指摘は Code scanning の `scorecard` カテゴリに出る。
- ワークフローの Action は、タグではなく完全な SHA で固定する。版はコメントに残し、Dependabot が更新する。
  CI で使う ruff も `.github/requirements-ci.txt` で版と wheel のハッシュを固定する。

Actions タブ:

- CI: Ubuntu の Python 3.10、3.12、3.14、Windows の 3.14、macOS の 3.14 でテストと検査を回す。
- Scorecard: 解析結果を SARIF でアップロードする。

バッジ:

```markdown
[![CI](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/torinky/situation-board-oss/badge)](https://securityscorecards.dev/viewer/?uri=github.com/torinky/situation-board-oss)
```

## 3. リポジトリ内で見る場所

- `LICENSE-APACHE`、`LICENSE-MIT`: ライセンスの全文。`pyproject.toml` の `license` は `Apache-2.0 OR MIT`。
- `THIRD_PARTY_NOTICES.md`: 同梱する Python、pywin32、外部スキル、参照した文書のライセンスと出所。
- `SECURITY.md`: 脆弱性の報告先と対象範囲。
- `docs/reference/windows-dev.md`: Windows とエアギャップの制約。

## 4. 手元で再現する

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
python3 scripts/check_ui_state.py
python3 scripts/docs_check.py
python3 scripts/check_harness.py
python3 scripts/check_windows_constraints.py
```

Windows では `scripts\check.cmd` が同じ7つを順に実行する。
`check.cmd` は初回に Git hooks も設定する。Linux と macOS では
`python3 scripts/install_git_hooks.py` を1回実行すると、UI ファイルをステージしたコミットの前に
`check_ui_text.py` が動く。

CI は `ruff check .` も回す。
ruff は `.github/requirements-ci.txt` で版とハッシュを固定している。
手元で先に通すときは、同じファイルから同じ wheel を取る。
`pip` の無い開発機では、PyPI の manylinux または Windows の wheel を展開して実行する。

実行時の依存を確認する。

```bash
python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies'])"
```

`[]` なら実行時の外部依存はない。
`outlook` の追加依存は任意であり、配布物には同梱しない。

## 5. 同梱物のライセンス

| 同梱物 | ライセンス | 入る配布物 |
|---|---|---|
| SituationBoard | Apache-2.0 OR MIT | 両方 |
| Python | PSF License | standalone のみ |
| pywin32 | PSF License | standalone のみ |

## 6. 更新の頻度

| 仕組み | 頻度 |
|---|---|
| CI | `main` への push と pull request |
| Code scanning | `main` への push と pull request |
| Dependabot | 週1回 |
| Scorecard | 週1回と `main` への push |

## 7. 限界

- 個人で維持している。脆弱性の修正期限は約束しない。
- Secret scanning は既定のプロバイダパターンと push protection を使う。非プロバイダパターンと妥当性チェックは無効のままで、有効化に必要な契約は未確認。
- エアギャップ先では自動更新を使わない。配布物を手で持ち込む。
- 検査は Windows 実機のすべての経路を再現しない。Outlook の実機確認は別に行う。
