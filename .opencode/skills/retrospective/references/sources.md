# 参考にした考え方

このスキルは、次の考え方を SituationBoard の一人開発に合わせて短くしたものである。

| 出所 | 取り入れたこと |
|---|---|
| Google SRE Book / Workbook "Postmortem Culture" | 人を責めず、原因と再発防止を書く。行動を残す。 |
| GitLab Handbook "Group Retrospectives" | 事実、洞察、行動の順に進める。参加者が話せる場を作る。 |
| Atlassian "Agile retrospectives" | 良かったことと改善点を出し、上位2件に絞り、所有者と期限を決める。 |
| 社内の別プロジェクトの skill-maintenance と work-notes-guide | 5問の Retrospective Gate、`local` / `reusable` / `retire` の分類、証拠の必須化。 |
| 別プロジェクトの retrospective スキル | AI エージェント特有の問いを5問に足す。事実と実機確認を分ける。 |
| `agent-retro`（giannimassi） | 会話の流れから訂正、停止、繰り返しを拾う。ツール出力の浪費とスキルの原因分類を見る。 |
| Bitwarden `retrospecting` | 深さをセッションの大きさで決める。会話ログ、git、テスト、利用者の声を分けて集める。文脈の上限を意識する。 |
| `context-retrospective`（jwynia） | 知識の欠落、配置の誤り、案内の過不足を見る。振り返りだけで終わる過ちを避ける。 |
| TeamRetro "AI agent retrospectives" | 摩擦を、証拠とコスト、原因ラベル1つ、チケット大の修正で記録する。エージェントに判断を任せない。 |

## このリポジトリ向けの省略

- 多人数の進行役、投票、感情の共有は省く。個人開発で再現できないため。
- 障害のタイムラインは、必要なときだけ「事実」に書く。
- 行動は最大3つ。一人で実行できる量に抑える。
- 学びの昇格は、証明できるまで待つ。思いつきで AGENTS を増やさない。

## 参照先

- https://sre.google/sre-book/postmortem-culture/
- https://sre.google/workbook/postmortem-culture/
- https://handbook.gitlab.com/handbook/engineering/careers/management/group-retrospectives/
- https://www.atlassian.com/agile/scrum/retrospectives
- https://github.com/giannimassi/agent-retro
- https://github.com/bitwarden/ai-plugins/blob/main/plugins/claude-retrospective/skills/retrospecting/SKILL.md
- https://github.com/jwynia/agent-skills/blob/main/skills/general/meta/context-retrospective/SKILL.md
- https://www.teamretro.com/guides/ai-agent-retrospectives/
