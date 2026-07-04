"""CLI エントリ。

    python -m testspec serve test_spec.md [--host 127.0.0.1] [--port 8000]
    python -m testspec export test_spec.md [out.xlsx]
"""

import argparse
import os
import sys


def _serve(args):
    import uvicorn

    from .server import create_app

    if not os.path.exists(args.markdown_file):
        print(f"エラー: ファイルが見つかりません: {args.markdown_file}", file=sys.stderr)
        sys.exit(1)
    app = create_app(args.markdown_file)
    url = f"http://{args.host}:{args.port}/"
    print(f"起動しました: {url}  (対象: {args.markdown_file})")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


def _export(args):
    from . import excel, parser

    doc = parser.parse_file(args.markdown_file)
    out = args.excel_file or (os.path.splitext(args.markdown_file)[0] + ".xlsx")
    with open(out, "wb") as f:
        f.write(excel.build_workbook_bytes(doc.test_cases))
    print(f"変換完了: {len(doc.test_cases)}件を {out} に保存しました")


def main():
    p = argparse.ArgumentParser(prog="testspec", description="Markdown テスト仕様 + 実行記録ツール")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("serve", help="ブラウザ表UIを起動する")
    s.add_argument("markdown_file")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(func=_serve)

    e = sub.add_parser("export", help="Excel を出力する")
    e.add_argument("markdown_file")
    e.add_argument("excel_file", nargs="?", default=None)
    e.set_defaults(func=_export)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
