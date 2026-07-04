"""ローカル Web サーバ（FastAPI）。

Markdown ファイルを読み書きし、ブラウザに表UIを配信する。実行記録は
`#### 実行履歴` テーブルへ書き戻し、Excel はエクスポートボタンで出力する。
"""

import os
from typing import Optional
from urllib.parse import quote

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

from . import excel, parser, writer
from .model import RESULT_VALUES, RunRecord

_WEB_DIR = os.path.join(os.path.dirname(__file__), "..", "web")


class RunInput(BaseModel):
    id: str
    result: str = "未実施"
    assignee: str = ""
    note: str = ""
    executed_at: Optional[str] = None


def create_app(md_path: str) -> FastAPI:
    md_path = os.path.abspath(md_path)
    app = FastAPI(title="markdown2testspec")

    def load():
        return parser.parse_file(md_path)

    def spec_payload():
        doc = load()
        return {
            "source": md_path,
            "results": RESULT_VALUES,
            "test_cases": [tc.to_api_dict() for tc in doc.test_cases],
        }

    @app.get("/", response_class=HTMLResponse)
    def index():
        with open(os.path.join(_WEB_DIR, "index.html"), "r", encoding="utf-8") as f:
            return f.read()

    @app.get("/api/spec")
    def get_spec():
        return spec_payload()

    @app.post("/api/runs")
    def add_run(inp: RunInput):
        if inp.result not in RESULT_VALUES:
            raise HTTPException(400, f"不正な結果値: {inp.result}")
        doc = load()
        if doc.find(inp.id) is None:
            raise HTTPException(404, f"テストケースが見つかりません: {inp.id}")
        record = RunRecord(
            assignee=inp.assignee.strip(),
            result=inp.result,
            note=inp.note.strip(),
            executed_at=(inp.executed_at or "").strip(),
        )
        try:
            new_text = writer.add_run(doc, inp.id, record)
            writer.save(doc, new_text)
        except RuntimeError as e:  # mtime 衝突など
            raise HTTPException(409, str(e))
        return spec_payload()

    @app.get("/api/export.xlsx")
    def export_xlsx():
        doc = load()
        data = excel.build_workbook_bytes(doc.test_cases)
        base = os.path.splitext(os.path.basename(md_path))[0]
        filename = f"{base}.xlsx"
        # 日本語ファイル名対応: ヘッダは latin-1 で符号化されるため、
        # ASCII フォールバックと RFC 5987 の filename* を併記する。
        ascii_base = base.encode("ascii", "ignore").decode().strip() or "export"
        disposition = (
            f'attachment; filename="{ascii_base}.xlsx"; '
            f"filename*=UTF-8''{quote(filename)}"
        )
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": disposition},
        )

    return app
