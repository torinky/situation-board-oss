---
status: active
type: reference
owner: torinky
updated: 2026-11-30
applies_to: v0.1.49
supersedes: []
superseded_by: null
---

# サブエージェントへの委任

この文書は、OpenCode と Claude Code のサブエージェントに仕事を渡す条件と手順を決める。
サブエージェントは会話を引き継がない。
渡す側が、目的、読むファイル、除外するもの、出力の形をブリーフに書く。

## 1. 目的

主セッションの文脈を、長い探索や大量の出力で埋めない。
独立した監査を並行して回し、判断の抜けを減らす。
判断そのものは主セッションと利用者が持つ。

## 2. 委任する仕事

次のすべてに当てはまるときだけ委任する。

- 成果が主セッションの次の判断に使える。
- 読む範囲をファイルかディレクトリで限定できる。
- 出力を表か短い箇条書きにできる。
- 主セッションが自分で書いている作業と重ならない。
- 失敗しても、主セッションが同じ検査をやり直せる。

向く仕事の例:

- 文書と実装のずれの一覧化。
- 差分に会社固有値、秘密、実データが入っていないかの検査。
- 変更案を不変条件と ADR に照らした批判。
- 広い検索の結果を、ファイル名と行番号だけに絞る。

## 3. 委任しない仕事

- 数回のツール呼び出しで終わる仕事。
- 設計の決定、優先順位の決定、利用者への確認。
- 自分が書いた変更の最終検証。証拠は主セッションが読む。
- 実データ、`site/`、`data/`、`logs/` を読む仕事。
- コミット、プッシュ、配布、外部への送信。
- サブエージェント自身に別のサブエージェントを起動させる仕事。

## 4. ブリーフに書くこと

サブエージェントは主セッションの会話を知らない。
次の6項目を、そのまま渡す。

```text
目的:     何を明らかにするか。1文。
読む:     読んでよいファイルとディレクトリ。最大4つを目安にする。
除外:     読まないもの。site/、data/、logs/、実データ、秘密。
出力:     表か箇条書き。列名か項目名を指定する。長さの上限を書く。
制約:     読み取り専用。編集、コミット、プッシュをしない。
判定:     何をもって「問題なし」とするか。
```

目的が1文にできない依頼は、まだ委任できる形になっていない。
先に主セッションで依頼を分ける。

## 5. 並列の上限

同時に動かすサブエージェントは2つまでにする。
3つ目が要るときは、1つ目の結果を読んでから足す。

理由は3つある。

- サブエージェントは同じ利用枠と計算資源を使う。
- 並列の調整そのものが主セッションの文脈を食う。
- このプロジェクトの作業は、同じファイルを触る順番に依存することが多い。

## 6. 権限

権限はプロンプトではなく、エージェントの定義ファイルに書く。
定義ファイルの制限はクライアントが強制する。

- 読み取り専用は `Read`、`Grep`、`Glob` にする。
- Claude Code の読み取り専用エージェントは `Bash` を付けない。差分は親セッションから受け取る。
- OpenCode の読み取り専用エージェントは `edit` と `shell` を全体で拒否し、`git diff`、`git status`、`git log`、`git show` だけを後から許可する。
- MCP と Web 取得も拒否する。
- `site/`、`data/`、`logs/`、`backups/`、`releases/`、`update/`、秘密、DB を読ませない。
- 編集、コミット、プッシュ、外部への送信をさせない。

## 7. 検証

サブエージェントの報告は、証拠ではない。
主セッションが次を確かめる。

1. 指摘されたファイルと行を開く。
2. 指摘が現在の差分でも再現するか確認する。
3. 必須コマンドを自分で実行する。
4. 直したら、同じ検査をもう一度通す。

必須コマンドは `PYTHONPATH=src python3 -m unittest discover -s tests`、
`python3 scripts/check_mock.py`、`python3 scripts/check_ui_text.py`、`python3 scripts/docs_check.py` である。
Windows の開発機では `scripts\check.cmd` を1回実行する。

## 8. 報告の形

報告は次を満たす。

- 最初に結論を1文で書く。
- 指摘は「重大度、場所、事実、直し方」の4列にする。
- 推測と確認済みを分ける。
- 読めなかったファイルと、その理由を書く。
- 指摘が無いときは「問題なし」と、確認した範囲を書く。

## 9. 置き場所

| クライアント | 置き場所 | 形式 |
|---|---|---|
| Claude Code | `.claude/agents/*.md` | YAML frontmatter と本文。本文が system prompt |
| OpenCode | `.opencode/agents/*.md` | YAML frontmatter と本文。本文が system prompt |

Claude Code の `tools` は許可リストである。
省略すると全ツールが使えるので、読み取り専用でも必ず書く。
`Bash` はコマンドを限定できないため、読み取り専用のエージェントには付けない。

Claude Code の `maxTurns` は、OpenCode の `steps` に対応する。上限は20〜25にする。

OpenCode の `permissions` は順に評価し、最後に一致した規則が効く。
`edit` と `shell` を全体で拒否し、必要な `shell` だけ後から許可する。

## 10. このプロジェクトのエージェント

| 名前 | 役割 | Claude Code | OpenCode |
|---|---|---|---|
| `docs-auditor` | 文書と実装のずれ、版数、リンク、frontmatter を監査する | Read、Grep、Glob | Read、Grep、Glob |
| `privacy-auditor` | 差分の会社固有値、秘密、実データ、fixture 規則を監査する | Read、Grep、Glob | Read、Grep、Glob、git の読み取り |
| `change-critic` | 変更案を不変条件、ADR、UX、契約に照らして批判し、代案を出す | Read、Grep、Glob | Read、Grep、Glob、git の読み取り |
| `windows-constraints-auditor` | 差分を Windows とエアギャップの制約に照らして監査する | Read、Grep、Glob | Read、Grep、Glob、git の読み取り |

4体はどれも書き込みをしない。
`change-critic` は判断を確定せず、方針の候補と代償を並べる。

## 11. 失敗したとき

- サブエージェントが読めない、または途中で止まったら、主セッションが同じ範囲を自分で読む。
- 報告がブリーフの形と違うときは、その報告を採用しない。
- 同じ指摘を2回続けて外したら、その仕事は委任に向かないと判断する。
- サブエージェントの失敗を理由に、必須コマンドを飛ばさない。

## 12. 禁止事項

- 実データ、件名、本文、宛先、実パスをブリーフと報告に書かない。
- 秘密を報告に写さない。見つけたときは場所と種類だけを書く。
- サブエージェントに `site/config.json`、`secrets.json`、DB、ログの中身を読ませない。
- サブエージェントにコミット、プッシュ、配布、外部チケットの更新をさせない。
- サブエージェントの報告だけを根拠に「完了」と言わない。

## 13. 出典

- Claude Code 公式「Subagents」: https://code.claude.com/docs/en/sub-agents
- Claude Code 公式「Best practices」: https://code.claude.com/docs/en/best-practices
- OpenCode 公式「Agents」: https://opencode.ai/docs/agents/
- Anthropic「How we built our multi-agent research system」: https://www.anthropic.com/engineering/multi-agent-research-system
- Rough Works「Claude Code subagents: when to delegate and when not to」: https://roughworks.ca/blog/claude-code-subagents/
