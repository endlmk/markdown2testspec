# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`markdown2testspec` is a Python CLI tool that converts Markdown-formatted test specifications into structured Excel files. It targets Japanese-language test documentation workflows.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run conversion (output defaults to <input>.xlsx)
python3 markdown_to_excel.py test_spec.md

# Run with explicit output path
python3 markdown_to_excel.py test_spec.md output.xlsx
```

The `.venv/` directory contains a Python 3.12.11 virtual environment.

## Architecture

The entire implementation is in a single file: `markdown_to_excel.py`.

**Data pipeline:**
1. Read Markdown file (UTF-8)
2. Parse with `MarkdownIt` into a token stream
3. Find `h3` headings matching `TC-(\d+):\s*(.+)` — each is a test case boundary
4. `parse_test_case_from_ast()` converts the token stream between headings into a `TestCase` dataclass, using Japanese section labels (`概要:`, `優先度:`, `テスト手順:`, etc.) to assign fields
5. All `TestCase` objects are converted to a `pandas` DataFrame, then written to Excel via `openpyxl` with formatting (column widths 10–50, text wrap, top-align)

**Key constructs:**
- `TestCase` (dataclass, lines 20–53): holds all fields; `to_dict()` maps them to Japanese column headers
- `parse_test_case_from_ast()` (lines 56–150): stateful parser over MarkdownIt tokens
- `markdown_to_excel()` (lines 153–251): orchestrates parsing → DataFrame → Excel output
- `main()` (lines 255–280): `argparse` CLI entry point

## Markdown Input Format

Test cases must use `h3` headings and Japanese section labels:

```markdown
### TC-001: Test Case Name

- 概要: Summary
- 優先度: 高
- 担当者: Name
- ステータス: 未実施
- テスト実施日時: 2024-01-01
- 前提条件:
  - Prerequisite
- テスト手順:
  1. Step 1
- 期待結果:
  - Expected result
- 実際の結果:
  - Actual result
- バグチケット:
  - BUG-001
- 備考:
  - Note
```
