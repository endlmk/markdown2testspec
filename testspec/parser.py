"""Markdown パーサ。

`### TC-XXX:` 見出しごとに TestCase を組み立て、仕様フィールドと
`#### 実行履歴` テーブルを分けて解析する。各 TestCase には書き戻し用の
行スパン（h3 の行・TC 終端行・実行履歴見出しの行）を付与する。

仕様フィールドの抽出ロジックは既存 ``markdown_to_excel.py`` の
``parse_test_case_from_ast`` を踏襲している。
"""

import os
import re
from typing import List, Optional

from markdown_it import MarkdownIt

from .model import Document, RunRecord, TestCase

# 仕様フィールドのみ。担当者/結果/実施日時などの記録は `#### 実行履歴` から取る。
_SPEC_SECTION_MAP = {
    "概要": "summary",
    "優先度": "priority",
    "前提条件": "prerequisites",
    "テスト手順": "steps",
    "期待結果": "expected_results",
    "備考": "notes",
}
_SINGLE_VALUE_FIELDS = {"summary", "priority"}

_HISTORY_HEADING = "実行履歴"


def _make_parser() -> MarkdownIt:
    # commonmark ベースにテーブル拡張を有効化（実行履歴テーブルの解析に必要）。
    return MarkdownIt("commonmark").enable("table")


def parse_text(text: str, source_path: Optional[str] = None,
               mtime: Optional[float] = None) -> Document:
    """Markdown 文字列を Document に解析する。"""
    md = _make_parser()
    tokens = md.parse(text)
    lines = text.split("\n")

    # h3 ごとにトークンを分割する。各セグメントは仕様トークンと実行履歴トークンを持つ。
    segments = []
    i = 0
    n = len(tokens)
    cur = None
    while i < n:
        t = tokens[i]
        if t.type == "heading_open" and t.tag == "h3":
            if cur is not None:
                segments.append(cur)
            inline = tokens[i + 1]
            cur = {
                "h3_line": t.map[0] if t.map else -1,
                "heading_text": inline.content.strip(),
                "content": [],
                "history_idx": None,  # content 内で実行履歴 h4 が始まるインデックス
                "history_line": None,
            }
            i += 3  # heading_open, inline, heading_close をスキップ
            continue
        if cur is not None:
            if (t.type == "heading_open" and t.tag == "h4"
                    and i + 1 < n and tokens[i + 1].type == "inline"
                    and tokens[i + 1].content.strip() == _HISTORY_HEADING):
                cur["history_idx"] = len(cur["content"])
                cur["history_line"] = t.map[0] if t.map else None
            cur["content"].append(t)
        i += 1
    if cur is not None:
        segments.append(cur)

    test_cases: List[TestCase] = []
    for si, seg in enumerate(segments):
        end_line = segments[si + 1]["h3_line"] if si + 1 < len(segments) else len(lines)
        tc = _build_testcase(seg, end_line)
        if tc is not None:
            test_cases.append(tc)

    return Document(text=text, test_cases=test_cases,
                    source_path=source_path, mtime=mtime)


def parse_file(path: str) -> Document:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    mtime = os.path.getmtime(path)
    return parse_text(text, source_path=path, mtime=mtime)


def _build_testcase(seg, end_line) -> Optional[TestCase]:
    match = re.match(r"^TC-(\d+):\s*(.+)$", seg["heading_text"])
    if not match:
        return None

    tc = TestCase(id=f"TC-{match.group(1)}", name=match.group(2).strip())
    tc._h3_line = seg["h3_line"]
    tc._tc_end_line = end_line
    tc._history_line = seg["history_line"]

    hist_idx = seg["history_idx"]
    if hist_idx is None:
        spec_tokens = seg["content"]
        history_tokens = []
    else:
        spec_tokens = seg["content"][:hist_idx]
        history_tokens = seg["content"][hist_idx:]

    _parse_spec_fields(spec_tokens, tc)
    tc.history = _parse_history(history_tokens)
    return tc


def _parse_spec_fields(content_tokens, tc: TestCase) -> None:
    """仕様フィールド（概要/優先度/前提条件/手順/期待結果/備考）を抽出する。"""
    current_section: Optional[str] = None
    section_data = {}
    list_depth = 0

    for token in content_tokens:
        if token.type in ("bullet_list_open", "ordered_list_open"):
            list_depth += 1
            continue
        if token.type in ("bullet_list_close", "ordered_list_close"):
            list_depth -= 1
            continue
        if token.type in ("list_item_open", "list_item_close",
                          "paragraph_open", "paragraph_close"):
            continue
        if token.type != "inline":
            continue

        text = token.content.strip()
        if not text:
            continue

        # 深さ1のリストアイテムのみセクション名として解釈する。
        if list_depth == 1:
            section_match = re.match(r"^(?:-\s*)?([^:：]+)[:：]\s*(.*)$", text)
            if section_match:
                section_name = section_match.group(1).strip()
                value = section_match.group(2).strip()
                if section_name in _SPEC_SECTION_MAP:
                    field = _SPEC_SECTION_MAP[section_name]
                    if value and field in _SINGLE_VALUE_FIELDS:
                        setattr(tc, field, value)
                        current_section = None
                    else:
                        current_section = field
                        section_data.setdefault(field, [])
                        if value:
                            section_data[field].append(value)
                else:
                    current_section = None
                continue

        # 深さ2以上はリストアイテムとして現在のセクションに追加。
        if current_section and current_section in section_data:
            section_data[current_section].append(text)

    for field, items in section_data.items():
        if field in _SINGLE_VALUE_FIELDS:
            if items:
                setattr(tc, field, items[0])
        else:
            setattr(tc, field, items)


def _parse_history(history_tokens) -> List[RunRecord]:
    """`#### 実行履歴` テーブルを RunRecord のリストに解析する（先頭が最新）。"""
    rows: List[List[str]] = []
    current_row: Optional[List[str]] = None
    cell_buf: Optional[str] = None

    for t in history_tokens:
        if t.type == "tr_open":
            current_row = []
        elif t.type in ("th_open", "td_open"):
            cell_buf = ""
        elif t.type == "inline":
            if current_row is not None and cell_buf is not None:
                cell_buf = t.content
        elif t.type in ("th_close", "td_close"):
            if current_row is not None:
                current_row.append(_uncell(cell_buf or ""))
            cell_buf = None
        elif t.type == "tr_close":
            if current_row is not None:
                rows.append(current_row)
            current_row = None

    records: List[RunRecord] = []
    for row in rows[1:]:  # 先頭行はヘッダ
        cells = (row + ["", "", "", ""])[:4]
        executed_at, assignee, result, note = cells
        records.append(RunRecord(
            executed_at=executed_at.strip(),
            assignee=assignee.strip(),
            result=(result.strip() or "未実施"),
            note=note.strip(),
        ))
    return records


def _uncell(s: str) -> str:
    """テーブルセルの表現を元の値に戻す（`<br>`→改行, `\\|`→`|`, `-`→空）。"""
    s = s.replace("<br>", "\n").replace("\\|", "|").strip()
    return "" if s == "-" else s
