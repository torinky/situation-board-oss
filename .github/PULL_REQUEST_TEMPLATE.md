## 変更の目的

<!-- 何を解決するか。1つか2つの文で書く。 -->

## 変更内容

<!-- 画面、データ、取得経路のどこが変わるか。 -->

## 確認

- [ ] `PYTHONPATH=src python3 -m unittest discover -s tests`
- [ ] `python3 scripts/check_mock.py`
- [ ] `python3 scripts/docs_check.py`
- [ ] UI を変えた場合、モックで保存、リセット、狭い幅を確認した
- [ ] 実データ、件名、本文、宛先、会社固有の値、秘密を差分に入れていない
- [ ] 取得できない値を `—`、`unknown`、`0` で区別している

## 設計文書

- [ ] `docs/design-decisions.md` を更新した
- [ ] `docs/workflow.md` を更新した
- [ ] `docs/reference/data-model.md` を更新した
- [ ] 文書の更新は不要

## 補足

<!-- 未確認の事項、Windows 実機で必要な確認、残した制約。 -->
