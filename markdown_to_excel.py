#!/usr/bin/env python3
"""
MarkdownからExcelへのテスト仕様書変換ツール

Markdown形式で記述されたテスト仕様書をExcelファイルに変換します。
"""

import argparse
import sys
from dataclasses import dataclass, field
from typing import List, Dict, Any
import re

import pandas as pd
from markdown_it import MarkdownIt
from openpyxl import Workbook
from openpyxl.styles import Alignment


@dataclass
class TestCase:
    """テストケースを表すデータクラス"""
    id: str = ""
    name: str = ""
    summary: str = ""
    priority: str = ""
    assignee: str = ""
    status: str = ""
    test_date: str = ""
    prerequisites: List[str] = field(default_factory=list)
    steps: List[str] = field(default_factory=list)
    expected_results: List[str] = field(default_factory=list)
    actual_results: List[str] = field(default_factory=list)
    bug_tickets: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Excel出力用の辞書に変換"""
        actual_text = "\n".join(self.actual_results)
        return {
            "テストケースID": self.id,
            "テスト項目名": self.name,
            "概要": self.summary,
            "優先度": self.priority,
            "前提条件": "\n".join(self.prerequisites),
            "テスト手順": "\n".join(self.steps),
            "期待結果": "\n".join(self.expected_results),
            "担当者": self.assignee,
            "テスト実施日時": self.test_date,
            "結果": actual_text,
            "実際の結果": actual_text,
            "備考": "\n".join(self.notes),
        }


def parse_test_case_from_ast(heading_token, content_tokens) -> TestCase:
    """
    ASTトークンからTestCaseオブジェクトを生成

    Args:
        heading_token: h3見出しのトークン
        content_tokens: 見出し以下のコンテンツトークン

    Returns:
        TestCase: パースされたテストケース
    """
    test_case = TestCase()

    # 見出しからIDと名前を抽出
    heading_text = heading_token.content.strip()
    match = re.match(r'^TC-(\d+):\s*(.+)$', heading_text)
    if match:
        test_case.id = f"TC-{match.group(1)}"
        test_case.name = match.group(2).strip()

    # セクションをパース
    current_section = None
    section_data = {}
    list_depth = 0

    section_map = {
        '概要': 'summary',
        '優先度': 'priority',
        '担当者': 'assignee',
        'ステータス': 'status',
        'テスト実施日時': 'test_date',
        '前提条件': 'prerequisites',
        'テスト手順': 'steps',
        '期待結果': 'expected_results',
        '実際の結果': 'actual_results',
        'バグチケット': 'bug_tickets',
        '備考': 'notes',
    }

    for token in content_tokens:
        if token.type in ('bullet_list_open', 'ordered_list_open'):
            list_depth += 1
            continue
        elif token.type in ('bullet_list_close', 'ordered_list_close'):
            list_depth -= 1
            continue
        elif token.type in ('list_item_open', 'list_item_close', 'paragraph_open', 'paragraph_close'):
            continue
        elif token.type == 'inline':
            text = token.content.strip()
            if not text:
                continue

            # トップレベルのリストアイテム（深さ1）のみセクション名としてパース
            if list_depth == 1:
                section_match = re.match(r'^(?:-\s*)?([^:]+):\s*(.*)$', text)
                if section_match:
                    section_name = section_match.group(1).strip()
                    value = section_match.group(2).strip()

                    if section_name in section_map:
                        current_section = section_map[section_name]
                        if value:
                            # 単一値
                            setattr(test_case, current_section, value)
                            section_data.pop(current_section, None)
                            current_section = None
                        else:
                            # リスト開始
                            section_data[current_section] = []
                    else:
                        current_section = None
                    continue

            # 深さ2以上はリストアイテムとして追加
            if current_section and current_section in section_data:
                section_data[current_section].append(text)

    # リストデータを設定
    for section, items in section_data.items():
        setattr(test_case, section, items)

    return test_case


def markdown_to_excel(markdown_file: str, excel_file: str) -> None:
    """
    MarkdownファイルをExcelファイルに変換

    Args:
        markdown_file: 入力Markdownファイルパス
        excel_file: 出力Excelファイルパス
    """
    try:
        # Markdownファイルを読み込み
        with open(markdown_file, 'r', encoding='utf-8') as f:
            markdown_content = f.read()

        # Markdownをパース
        md = MarkdownIt()
        tokens = md.parse(markdown_content)

        test_cases = []
        current_heading = None
        current_content = []

        for token in tokens:
            if token.type == 'heading_open' and token.tag == 'h3':
                # 前のテストケースを処理
                if current_heading and current_content:
                    test_case = parse_test_case_from_ast(current_heading, current_content)
                    test_cases.append(test_case)

                # 新しい見出し開始
                current_heading = None
                current_content = []

            elif token.type == 'heading_close' and token.tag == 'h3':
                # 見出し終了
                continue

            elif token.type == 'inline' and current_heading is None:
                # 見出しのinline
                current_heading = token

            elif current_heading is not None:
                # コンテンツ追加
                current_content.append(token)

        # 最後のテストケースを処理
        if current_heading and current_content:
            test_case = parse_test_case_from_ast(current_heading, current_content)
            test_cases.append(test_case)

        if not test_cases:
            print("警告: テストケースが見つかりませんでした", file=sys.stderr)
            return

        # DataFrameに変換
        data = [tc.to_dict() for tc in test_cases]
        df = pd.DataFrame(data)

        # 列順を固定（添付画像に合わせる）
        preferred_columns = [
            'テストケースID',
            'テスト項目名',
            '概要',
            '優先度',
            '前提条件',
            'テスト手順',
            '期待結果',
            '担当者',
            'テスト実施日時',
            '結果',
            '備考'
        ]
        existing_columns = [col for col in preferred_columns if col in df.columns]
        df = df[existing_columns]

        # Excelファイルに書き込み
        with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='テストケース', index=False)

            # フォーマット調整
            workbook = writer.book
            worksheet = writer.sheets['テストケース']

            # 列幅調整とスタイル設定
            for col_num, column_title in enumerate(df.columns, 1):
                column_letter = worksheet.cell(row=1, column=col_num).column_letter
                worksheet.column_dimensions[column_letter].width = min(50, max(len(column_title) + 2, 10))

                # テキスト折り返しと上揃え
                for row_num in range(1, len(df) + 2):
                    cell = worksheet.cell(row=row_num, column=col_num)
                    cell.alignment = Alignment(wrap_text=True, vertical='top')

        print(f"変換完了: {len(test_cases)}件のテストケースを {excel_file} に保存しました")

    except FileNotFoundError:
        print(f"エラー: ファイル '{markdown_file}' が見つかりません", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"エラー: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description='MarkdownからExcelへのテスト仕様書変換ツール'
    )
    parser.add_argument(
        'markdown_file',
        help='入力Markdownファイル'
    )
    parser.add_argument(
        'excel_file',
        nargs='?',
        default=None,
        help='出力Excelファイル（省略時は入力ファイル名.xlsx）'
    )

    args = parser.parse_args()

    # 出力ファイル名が指定されていない場合
    if args.excel_file is None:
        import os
        base_name = os.path.splitext(args.markdown_file)[0]
        args.excel_file = f"{base_name}.xlsx"

    # 変換実行
    markdown_to_excel(args.markdown_file, args.excel_file)


if __name__ == '__main__':
    main()
