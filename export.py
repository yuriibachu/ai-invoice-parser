"""Write results to an Excel workbook: one summary row per invoice, a line-items sheet, review flags highlighted."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from extractor import Result

REVIEW_FILL = PatternFill("solid", fgColor="FFF2CC")
HEADERS = ["File", "Vendor", "Invoice #", "Date", "Due", "Currency", "Subtotal", "Tax", "Total", "Status", "Issues"]


def to_excel(results: list[Result], path: str | Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"
    ws.append(HEADERS)
    items = wb.create_sheet("Line items")
    items.append(["File", "Invoice #", "Description", "Qty", "Unit price", "Amount"])

    for r in results:
        inv = r.invoice
        status = "Needs review" if r.needs_review else "OK"
        if inv:
            ws.append([r.file, inv.vendor, inv.invoice_number, inv.invoice_date, inv.due_date, inv.currency,
                       inv.subtotal, inv.tax, inv.total, status, "; ".join(r.issues)])
            for it in inv.line_items:
                items.append([r.file, inv.invoice_number, it.description, it.quantity, it.unit_price, it.amount])
        else:
            ws.append([r.file, None, None, None, None, None, None, None, None, status, "; ".join(r.issues)])
        if r.needs_review:
            for cell in ws[ws.max_row]:
                cell.fill = REVIEW_FILL

    for sheet in (ws, items):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "A2"
        for col in sheet.columns:
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[col[0].column_letter].width = min(max(width + 2, 10), 60)
    for col in "GHI":
        for cell in ws[col][1:]:
            cell.number_format = "#,##0.00"

    out = Path(path)
    wb.save(out)
    return out
