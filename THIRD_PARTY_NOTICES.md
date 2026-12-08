# 第三者のソフトウェアと文書

SituationBoard は、次の第三者成果物を含む、または実行時に使う。
ライセンス全文は、それぞれの配布物に含まれるものを優先する。

## リポジトリに含むもの

### frontend-design

- 出所: https://github.com/anthropics/skills
- commit: `e4bb5d960d87126ff3b3a8af1a104b7db67560ba`
- パス: `skills/frontend-design/SKILL.md`
- ライセンス: Apache License 2.0
- 置き場所: `.agents/skills/frontend-design/`
- 変更: なし
- ライセンス全文: `.agents/skills/frontend-design/LICENSE.txt`

## 配布物に含むもの

### Python

- 出所: https://www.python.org/
- ライセンス: Python Software Foundation License
- 含む配布物: `standalone`
- 備考: Python 本体、標準ライブラリ、必要な DLL を含む。

### pywin32

- 出所: https://github.com/mhammond/pywin32
- ライセンス: Python Software Foundation License
- 含む配布物: `standalone`
- 備考: Outlook の COM 連携に使う。

## 実行時に導入する任意の依存

### outlook-mcp-server

- 出所: PyPI
- 版: 0.1.1
- ライセンス: 配布元のライセンスに従う。
- 備考: Windows の Outlook 連携を使うときだけ導入する。リポジトリには同梱しない。

## 開発にだけ使う任意の依存

- 出所: https://github.com/microsoft/playwright-python
- ライセンス: Apache License 2.0
- 含む配布物: なし
- 備考: `e2e` の extra でだけ導入する。ブラウザは `python -m playwright install chromium` で別に取得し、リポジトリと配布物には含めない。

## 文書

### Contributor Covenant 2.1

- 出所: https://www.contributor-covenant.org/version/2/1/code_of_conduct/
- ライセンス: Creative Commons Attribution 4.0 International
- 使う場所: `CODE_OF_CONDUCT.md`
- 変更: 短縮し、日本語に訳した。
