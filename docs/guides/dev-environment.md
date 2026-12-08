---
status: active
type: guide
owner: torinky
updated: 2026-12-08
applies_to: v0.1.47
supersedes: []
superseded_by: null
---

# 開発環境

> 対象: このリポジトリで開発する人
> Windows でだけ起きる問題は [../reference/windows-dev.md](../reference/windows-dev.md) を読む。

## 1. 結論

開発の主環境は Windows ネイティブにする。
製品が Windows でだけ動くため、COM、`.cmd`、ファイルロック、tzdata を同じ環境で確かめられる。

- 作業ツリーの正本は Windows の NTFS 上の clone に置く。例: `C:\dev\<repo>`。
- 検査は `scripts\check.cmd` を1回実行する。
- 配布は同じ clone で `scripts\build.cmd` を実行する。
- Windows 以外の環境は、文書とモックの確認、git の履歴操作の補助に使う。
- 同じツリーを Windows と別の環境の両方から編集しない。同期は git の push と pull で行う。

## 2. 初回セットアップ

### 2.1 Windows

1. Developer Mode を有効にする。設定 → システム → 開発者向け → 開発者モード。
2. git の改行と symlink を固定する。

```bat
git config --global core.autocrlf false
git config --global core.symlinks true
```

3. Python 3.14 を入れる。`winget install --id Python.Python.3.14 --exact --scope user`。
   実体の Python か確かめる。`python -c "import sys; print(sys.executable)"` が
   `...\Programs\Python\Python314\python.exe` を返す。`WindowsApps` を含むなら Store のエイリアスであり、実体ではない。
4. Node 22 以上を入れる。Playwright MCP が `npx` を使う。
5. clone する。

```bat
mkdir C:\dev
git clone <repository-url> C:\dev\<repo>
```

6. 仮想環境を作る。`check.cmd` は `.venv\Scripts\python.exe` があればそれを使う。

```bat
cd C:\dev\<repo>
python -m venv .venv
```

7. ブラウザ確認（E2E）もローカルで動かす場合は、固定した版の Playwright と Chromium を入れる。
   Playwright MCP は Node 側で動く別のもので、Python の `playwright` パッケージは入らない。
   Playwright の版を上げたら、`playwright install chromium` をやり直す。
   入れていない環境と CI では E2E を skip する。
   E2E テストを変えたときは、この環境で1回実行し、skip を通過として数えない。

```bat
.venv\Scripts\python.exe -m pip install -e ".[e2e]"
.venv\Scripts\python.exe -m playwright install chromium
```

8. 検査を通す。

```bat
scripts\check.cmd
```

`OK: unittest, check_mock, docs_check, check_windows_constraints` が出れば準備は終わり。

### 2.2 Windows 以外の環境（補助）

Windows 以外の環境にも clone を置く場合は、同じツリーを両方から編集しない。
詳細な注意は非公開の開発環境の記録に残す。

## 3. 日常の手順

1. 変更する。
2. `scripts\check.cmd` を通す。
3. 会社固有の値、実パス、メール本文、件名が差分に無いことを確認する。
4. commit して push する。
5. 配布するときは `scripts\build.cmd` を引数なしで実行する。既定は client-setup と standalone の両方。

UI を変えたときは `python scripts\build_mock.py` でモックを作り、ブラウザで保存、リセット、狭い幅を確認する。
Playwright MCP は `file://` を開けない。モックは HTTP で配る。

```bat
python -m http.server 8791 --directory mock\dist
```

`http://127.0.0.1:8791/situation-board-mock.html` を開く。
表示できることと、保存、リセット、狭い幅の操作ができることは別である。操作まで確認する。

## 4. つまずいたとき

| 症状 | 原因 | 対処 |
|---|---|---|
| `python` が Microsoft Store を開く | アプリ実行エイリアスが実体より先にある | 設定 → アプリ → アプリ実行エイリアスで `python` を切る。または `.venv` を作る |
| `python3` が Microsoft Store を開く | Windows の Python は `python3.exe` を入れない | Windows では `python` を使う。エイリアスを切るなら設定 → アプリ → アプリ実行エイリアス |
| `.claude/skills/retrospective` がテキストファイルになる | Developer Mode が無効、`core.symlinks=false` | Developer Mode を有効にし、設定を直して clone し直す |
| 触っていないファイルが全部差分になる | `core.autocrlf=true` | `false` にして `git checkout -- .` |
| `.cmd` だけ LF で検査に落ちる | 属性は内容が同じファイルに再適用されない | 該当ファイルを消して `git checkout -- <path>` |
| `check.cmd` が `python` を見つけない | PATH が古い、またはエイリアスが先 | 新しいターミナルで実行する。`.venv` を作る |

## 5. 確認済みと未確認

確認済み（2026-12-08、Windows 11）:

- Python 3.14.10、Node 24、git 2.45 で clone できた。
- Developer Mode を有効にすると symlink が作れた。
- `.cmd` は CRLF、`.py` は LF で checkout された。
- `.venv` を作り、`scripts\check.cmd` が unittest、check_mock、docs_check、check_windows_constraints を通した。
- OpenCode Desktop から `scripts\check.cmd` を実行できた（skip 3）。
- Playwright Python 1.65.3 と Chromium 1255 を `.venv` に入れ、検索 E2E 2件が通った。
- Playwright MCP で HTTPS のページと、HTTP で配ったモックを表示できた。
- Context7 MCP が応答し、DCP プラグインとスキル、サブエージェントが動いた。

未確認:

- `scripts\build.cmd` による配布パッケージの作成。
- Windows と別の環境の間で push と pull だけを使って往復する運用。
