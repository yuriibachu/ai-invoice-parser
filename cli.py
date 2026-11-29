"""Usage: python cli.py ./invoices -o invoices.xlsx"""
from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from export import to_excel
from extractor import MEDIA_TYPES, anthropic_reader, extract


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser(description="Extract invoices to Excel with AI + math checks")
    ap.add_argument("folder", type=Path)
    ap.add_argument("-o", "--output", default="invoices.xlsx")
    args = ap.parse_args()

    files = sorted(p for p in args.folder.iterdir() if p.suffix.lower() in MEDIA_TYPES)
    reader, seen, results = anthropic_reader(), set(), []
    for f in files:
        r = extract(f, reader, seen)
        results.append(r)
        print(f"{'⚠️ ' if r.needs_review else '✅'} {f.name}" + (f" — {'; '.join(r.issues)}" if r.issues else ""))

    out = to_excel(results, args.output)
    flagged = sum(r.needs_review for r in results)
    print(f"\n{len(results)} invoices → {out} ({flagged} need review)")


if __name__ == "__main__":
    main()
