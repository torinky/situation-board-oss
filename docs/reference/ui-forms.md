---
status: active
type: reference
owner: torinky
updated: 2026-12-07
applies_to: v0.1.51
supersedes: []
superseded_by: null
---

# フォーム

入力欄の幅、単位、ラベル、エラー、検索の基準を決める。
トークンと部品の共通規則は [ui-design-system.md](ui-design-system.md)、画面の骨格は [ui-layout-patterns.md](ui-layout-patterns.md) を正とする。

入力欄は `.sb-field` でまとめる。
幅は想定する入力の桁数と単位で決め、すべて同じ幅にしない。

- `<label for>` と `id` を結ぶ。ラベルは入力欄の上に置く。
- 入力欄の文字は 16px にする。`font: inherit; font-size: max(1rem, 1em)` を使う。
- 入力欄の高さは 44px 以上にする。タッチ操作を想定する箇所は 48px を目標にする。
- 数値は桁数から幅を決める。`--sb-field-num-3`、`--sb-field-num-4`、`--sb-field-num-6` を使う。
- 単位は入力欄の外に `.sb-unit` で置き、ラベルにも書く。単位だけに意味を持たせない。
- 日付は `--sb-field-date`、時刻は `--sb-field-time` を使う。
- 短いコードは `--sb-field-short`、メールは `--sb-field-medium`、URL は `--sb-field-long` を使う。
- テキストエリアは `--sb-textarea-min` から `--sb-textarea-max` の範囲で使う。`resize: vertical` を許す。
- `field-sizing: content` は入力に合わせた幅に使ってよい。対応しない環境では固定幅のクラスに落とす。
- 必須と書式は placeholder だけで示さない。ラベルか常時表示の補助文に書く。
- エラーは入力欄の下に出す。`aria-invalid="true"` と `aria-describedby` を付け、最初のエラーへフォーカスを移す。
- 入力中にエラーを出さない。`blur` か送信で出し、直ったら `input` で消す。
- 設定の保存エラーは設定パネルの下部に出す。原因と次の行動を日本語で書き、サーバのコードは折りたたみの「詳細」に置く。
- 検索と絞り込みは `<search>` を使う。

| 入力 | クラス | 幅 | 例 |
|---|---|---|---|
| 3桁までの数 | `.is-num-3` | `calc(3ch + 2.4rem)` | 保持日数 |
| 4桁までの数 | `.is-num-4` | `calc(4ch + 2.4rem)` | 間隔（秒） |
| 6桁までの数 | `.is-num-6` | `calc(6ch + 2.4rem)` | ポート番号 |
| 日付 | `.is-date` | `9.5rem` | 開始日 |
| 時刻 | `.is-time` | `6.5rem` | 開始時刻 |
| 短いコード | `.is-short` | `12ch` | モデル名 |
| メール、短い URL | `.is-medium` | `24ch` | 連絡先 |
| 長い URL | `.is-long` | `40ch` | 参照 URL |
| 本文 | `.sb-textarea` | 100%、最大 `40ch` | 返信の下書き |
| 選択肢 | `.sb-select` | 最小 `24ch` | 既定の表示 |

単位がある入力は、次の形にする。

```html
<div class="sb-field">
  <label for="interval">自動整理の間隔（秒）</label>
  <div class="sb-field-unit">
    <input class="sb-input is-num-4" id="interval" name="interval"
           type="number" inputmode="numeric" min="0" max="3600" step="1">
    <span class="sb-unit" aria-hidden="true">秒</span>
  </div>
  <p class="sb-field-hint">0で止める。3600秒まで。</p>
</div>
```
