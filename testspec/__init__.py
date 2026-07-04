"""testspec: Markdown をソースとするテスト仕様 + 実行記録の往復ツール。

- Markdown の各 `### TC-XXX:` を1テストケースとして解析する。
- 各テストケース直下の `#### 実行履歴` テーブルを実行記録として読み書きする。
- 仕様フィールド（概要/優先度/前提条件/手順/期待結果/備考）は決して書き換えず、
  ツールが所有するのは `#### 実行履歴` セクションのみ（外科的スプライス書き戻し）。
"""

from .model import Document, RunRecord, TestCase, RESULT_VALUES

__all__ = ["Document", "RunRecord", "TestCase", "RESULT_VALUES"]
