"""Excel エクスポート。

各テストケースの仕様フィールドに、最新の実行記録（担当者/実施日時/結果/備考）を
合わせた11列の xlsx を生成する。既存 ``markdown_to_excel.py`` の列構成を踏襲。
"""

import io
from typing import List

import pandas as pd
from openpyxl.styles import Alignment

from .model import TestCase

COLUMNS = [
    "テストケースID", "テスト項目名", "概要", "優先度", "前提条件",
    "テスト手順", "期待結果", "担当者", "テスト実施日時", "結果", "備考",
]


def _row(tc: TestCase) -> dict:
    latest = tc.latest
    # 仕様側 備考 と 実行記録側 備考 を両方持つが、Excel の「備考」は
    # 仕様の備考を基本にし、最新実行の備考があれば併記する。
    spec_note = "\n".join(tc.notes)
    run_note = latest.note if latest else ""
    note = "\n".join(x for x in (spec_note, run_note) if x)
    return {
        "テストケースID": tc.id,
        "テスト項目名": tc.name,
        "概要": tc.summary,
        "優先度": tc.priority,
        "前提条件": "\n".join(tc.prerequisites),
        "テスト手順": "\n".join(tc.steps),
        "期待結果": "\n".join(tc.expected_results),
        "担当者": latest.assignee if latest else "",
        "テスト実施日時": latest.executed_at if latest else "",
        "結果": latest.result if latest else "未実施",
        "備考": note,
    }


def build_workbook_bytes(test_cases: List[TestCase]) -> bytes:
    """テストケース群を xlsx バイト列に変換して返す。"""
    df = pd.DataFrame([_row(tc) for tc in test_cases], columns=COLUMNS)

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="テストケース", index=False)
        worksheet = writer.sheets["テストケース"]
        for col_num, title in enumerate(df.columns, 1):
            letter = worksheet.cell(row=1, column=col_num).column_letter
            worksheet.column_dimensions[letter].width = min(50, max(len(title) + 2, 10))
            for row_num in range(1, len(df) + 2):
                worksheet.cell(row=row_num, column=col_num).alignment = Alignment(
                    wrap_text=True, vertical="top")
    return buf.getvalue()
