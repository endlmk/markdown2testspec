"""パーサ・書き戻しの回帰テスト。

書き戻しの非破壊性（履歴区間以外のバイト列不変）と、実行記録の積み増しを担保する。
"""

import os

from testspec import parser, writer
from testspec.model import RunRecord

FIXTURE = os.path.join(os.path.dirname(__file__), "..", "test_spec.md")


def _load_text():
    with open(FIXTURE, "r", encoding="utf-8") as f:
        return f.read()


def test_parse_spec_fields():
    doc = parser.parse_text(_load_text())
    assert [tc.id for tc in doc.test_cases] == ["TC-001", "TC-002"]
    tc = doc.test_cases[0]
    assert tc.name == "ログイン機能のテスト"
    assert tc.priority == "高"
    assert tc.prerequisites == ["ブラウザが起動している", "テスト用アカウントが存在する"]
    assert len(tc.steps) == 3
    assert len(tc.expected_results) == 2
    assert tc.history == []


def test_add_run_appends_history_and_is_nondestructive():
    text = _load_text()
    doc = parser.parse_text(text, source_path="dummy.md")
    new_text = writer.add_run(doc, "TC-001", RunRecord(
        assignee="mishima", result="PASS", note="OK", executed_at="2026-07-04 10:00"))

    # 再パース: TC-001 に履歴1件、TC-002 は履歴なし
    doc2 = parser.parse_text(new_text)
    assert len(doc2.find("TC-001").history) == 1
    assert doc2.find("TC-001").latest_result == "PASS"
    assert doc2.find("TC-002").history == []

    old_lines = text.split("\n")
    new_lines = new_text.split("\n")

    # 非破壊性1: 触っていない TC-002 ブロックはバイト列不変
    old_tc2 = old_lines[old_lines.index("### TC-002: パスワードリセット機能"):]
    new_tc2 = new_lines[new_lines.index("### TC-002: パスワードリセット機能"):]
    assert old_tc2 == new_tc2

    # 非破壊性2: TC-001 の仕様フィールド行（履歴見出しより上・末尾空行を除く）は不変
    hist_idx = new_lines.index("#### 実行履歴")
    new_spec = new_lines[:hist_idx]
    while new_spec and new_spec[-1].strip() == "":
        new_spec.pop()
    old_spec = old_lines[:old_lines.index("### TC-002: パスワードリセット機能")]
    while old_spec and old_spec[-1].strip() == "":
        old_spec.pop()
    assert new_spec == old_spec


def test_second_run_prepends_not_overwrites():
    doc = parser.parse_text(_load_text(), source_path="dummy.md")
    t1 = writer.add_run(doc, "TC-001", RunRecord(result="FAIL", executed_at="2026-07-01 09:00"))
    doc2 = parser.parse_text(t1, source_path="dummy.md")
    t2 = writer.add_run(doc2, "TC-001", RunRecord(result="PASS", executed_at="2026-07-04 10:00"))
    doc3 = parser.parse_text(t2)
    hist = doc3.find("TC-001").history
    assert [r.result for r in hist] == ["PASS", "FAIL"]  # 最新が先頭


def test_pipe_in_note_roundtrips():
    doc = parser.parse_text(_load_text(), source_path="dummy.md")
    t = writer.add_run(doc, "TC-001", RunRecord(result="FAIL", note="a|b と改行\nあり"))
    doc2 = parser.parse_text(t)
    note = doc2.find("TC-001").history[0].note
    assert note == "a|b と改行\nあり"
