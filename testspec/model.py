"""データモデル。

仕様フィールド（人が書く不変領域）と実行記録（ツールが管理する `#### 実行履歴`）を
分けて保持する。行スパン情報（``_h3_line`` 等）は書き戻し用の内部情報で、
API/JSON には出さない。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# 実行結果の enum（表示ラベル兼値）。UI のセレクトもこの順で並べる。
RESULT_VALUES = ["未実施", "PASS", "FAIL", "BLOCKED", "SKIP"]


@dataclass
class RunRecord:
    """1回のテスト実行記録（`#### 実行履歴` テーブルの1行に対応）。"""

    executed_at: str = ""
    assignee: str = ""
    result: str = "未実施"
    note: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "executed_at": self.executed_at,
            "assignee": self.assignee,
            "result": self.result,
            "note": self.note,
        }


@dataclass
class TestCase:
    """1テストケース。仕様フィールド + 実行履歴 + 書き戻し用の行スパン。"""

    id: str = ""
    name: str = ""
    summary: str = ""
    priority: str = ""
    prerequisites: List[str] = field(default_factory=list)
    steps: List[str] = field(default_factory=list)
    expected_results: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    history: List[RunRecord] = field(default_factory=list)

    # --- 書き戻し用の内部メタ（API へは出さない） ---
    _h3_line: int = -1  # この TC の `### TC-...` 見出しの行(0-indexed)
    _tc_end_line: int = -1  # この TC ブロックの排他的終端行（次の h3 見出し行 or EOF）
    _history_line: Optional[int] = None  # `#### 実行履歴` 見出しの行。無ければ None

    @property
    def latest_result(self) -> str:
        """最新（先頭）の実行結果。履歴が無ければ「未実施」。"""
        return self.history[0].result if self.history else "未実施"

    @property
    def latest(self) -> Optional[RunRecord]:
        return self.history[0] if self.history else None

    def to_api_dict(self) -> Dict[str, Any]:
        """UI/JSON 用の辞書。内部メタは含めない。"""
        return {
            "id": self.id,
            "name": self.name,
            "summary": self.summary,
            "priority": self.priority,
            "prerequisites": self.prerequisites,
            "steps": self.steps,
            "expected_results": self.expected_results,
            "notes": self.notes,
            "history": [r.to_dict() for r in self.history],
            "latest_result": self.latest_result,
        }


@dataclass
class Document:
    """パース済みドキュメント全体。書き戻しは常に ``text`` を基点にスプライスする。"""

    text: str
    test_cases: List[TestCase]
    source_path: Optional[str] = None
    mtime: Optional[float] = None

    def find(self, tc_id: str) -> Optional[TestCase]:
        for tc in self.test_cases:
            if tc.id == tc_id:
                return tc
        return None
