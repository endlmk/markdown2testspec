"""書き戻し（外科的スプライス）。

仕様フィールドは触らず、各 TC の `#### 実行履歴` セクションだけを再生成して
差し替える。変更対象（``touched_ids``）以外の TC はバイト列を verbatim に保つ。
行インデックスがずれないよう、TC を下から順に処理する。
"""

import os
import time
from typing import Iterable, List, Optional

from .model import Document, RunRecord, TestCase

_HISTORY_HEADER = ["#### 実行履歴", "",
                   "| 実施日時 | 担当者 | 結果 | 備考 |",
                   "|---|---|---|---|"]


def now_stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M")


def add_run(doc: Document, tc_id: str, record: RunRecord) -> str:
    """指定 TC に実行記録を1件追加（先頭 = 最新）し、書き戻し後のテキストを返す。"""
    tc = doc.find(tc_id)
    if tc is None:
        raise KeyError(f"テストケースが見つかりません: {tc_id}")
    if not record.executed_at:
        record.executed_at = now_stamp()
    tc.history.insert(0, record)
    return render(doc, touched_ids={tc_id})


def render(doc: Document, touched_ids: Iterable[str]) -> str:
    """``touched_ids`` の TC の実行履歴セクションだけを差し替えたテキストを返す。"""
    touched = set(touched_ids)
    lines = doc.text.split("\n")

    # 下から処理して上流の行インデックスを不変に保つ。
    for tc in sorted(doc.test_cases, key=lambda t: t._h3_line, reverse=True):
        if tc.id not in touched:
            continue
        new_block = _rebuild_block(lines, tc)
        lines[tc._h3_line:tc._tc_end_line] = new_block

    return "\n".join(lines)


def _rebuild_block(lines: List[str], tc: TestCase) -> List[str]:
    block = lines[tc._h3_line:tc._tc_end_line]
    if tc._history_line is not None:
        # 既存の実行履歴以降を捨て、仕様部分だけ残す。
        rel = tc._history_line - tc._h3_line
        spec_lines = block[:rel]
    else:
        spec_lines = list(block)

    # 仕様部分末尾の空行を落として、履歴ブロックとの間隔を1行に正規化する。
    while spec_lines and spec_lines[-1].strip() == "":
        spec_lines.pop()

    return spec_lines + [""] + _render_history_block(tc) + [""]


def _render_history_block(tc: TestCase) -> List[str]:
    out = list(_HISTORY_HEADER)
    for r in tc.history:
        out.append("| {} | {} | {} | {} |".format(
            _cell(r.executed_at), _cell(r.assignee), _cell(r.result), _cell(r.note)))
    return out


def _cell(s: Optional[str]) -> str:
    s = (s or "").strip()
    if s == "":
        return "-"
    return s.replace("|", "\\|").replace("\n", "<br>")


def save(doc: Document, new_text: str, backup: bool = True,
         check_mtime: bool = True) -> None:
    """書き戻し結果をファイルへ保存する（.bak を残し、mtime 衝突を検出）。"""
    path = doc.source_path
    if not path:
        raise ValueError("source_path が無いため保存できません")

    if check_mtime and doc.mtime is not None and os.path.exists(path):
        current = os.path.getmtime(path)
        if current > doc.mtime + 1e-6:
            raise RuntimeError(
                "ファイルが外部で変更されています。再読み込みしてください: " + path)

    if backup and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            original = f.read()
        with open(path + ".bak", "w", encoding="utf-8") as f:
            f.write(original)

    with open(path, "w", encoding="utf-8") as f:
        f.write(new_text)
