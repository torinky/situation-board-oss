"""仕事の画面だけが共通のボタンから外れた場合も検出する。"""

import unittest

from scripts import check_design_system as design


class DrawerChecksTest(unittest.TestCase):
    def test_motion_requires_both_directions_and_reduced_motion(self):
        motion, preview, drawer = [
            path.read_text(encoding="utf-8") for path in (design.MOTION, design.PREVIEW_CSS, design.DRAWER)
        ]
        self.assertEqual(design.check_motion(motion, preview, drawer), [])
        for missing in (".sb-job-drawer", ".sb-ticket-drawer", "translateX", "translateY", "--sb-fold-time", 'data-sb-motion="reduce"'):
            with self.subTest(missing=missing):
                self.assertTrue(design.check_motion(motion.replace(missing, ""), preview, drawer))
        hidden = ".sb-board-extra:not([open]) { display: none; }"
        self.assertTrue(design.check_motion(motion, preview + hidden, drawer))
        self.assertTrue(design.check_motion(motion, preview, drawer.replace("setPointerCapture", "")))

    def test_mutations_break_drawer_contract(self):
        files = [design.JS, design.CSS, design.WORK_JS, design.WORK_CSS, design.SAMPLE]
        source = [path.read_text(encoding="utf-8") for path in files]
        self.assertEqual(design.check_drawer_actions(*source), [])
        for index, old, new in (
            (0, "'is-back', 'chevron'", "'is-back', 'close'"),
            (1, "border: 1px solid color-mix(in srgb, var(--sb-line-strong) 56%, var(--sb-dim));", "border: none;"),
            (2, "body.append(kit.backButton(function () { detail(id); }, 'メールに戻る'));", "button(body, '戻る', () => detail(id));"),
            (2, "form.append(kit.backButton(function () {", "form.append(button(function () {"),
            (3, ".sb-w-entry {", ".is-back { border: none; } .sb-w-entry {"),
            (4, "sb-drawer-action is-back", "is-ghost"),
        ):
            with self.subTest(file=files[index].name):
                mutated = source.copy()
                mutated[index] = mutated[index].replace(old, new)
                self.assertNotEqual(mutated[index], source[index], old)
                self.assertTrue(design.check_drawer_actions(*mutated))

    def test_ticket_operations_stay_in_the_shared_management_section(self):
        live = design.LIVE_JS.read_text(encoding="utf-8")
        work = design.WORK_JS.read_text(encoding="utf-8")
        self.assertEqual(design.check_ticket_state(live, work), [])
        for word in ("紐づけ済み", "再確認する", "候補を確認する", "チケットを選ぶ", "action(manage,"):
            with self.subTest(removed=word):
                self.assertTrue(design.check_ticket_state(live.replace(word, ""), work))
        self.assertTrue(design.check_ticket_state(live, work.replace("window.SB.ticketPanel(", "")))
