"""Extract structured data from invoice PDFs/images with an LLM, then verify the numbers in code."""
from __future__ import annotations

import base64
import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, Field

MEDIA_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

PROMPT = """Extract this invoice as JSON only, no prose:
{"vendor": str, "invoice_number": str, "invoice_date": "YYYY-MM-DD", "due_date": "YYYY-MM-DD" or null,
 "currency": "ISO code", "line_items": [{"description": str, "quantity": number, "unit_price": number, "amount": number}],
 "subtotal": number, "tax": number, "total": number}
Use null for anything not on the document. Do not calculate missing values — copy what is printed."""

# A Reader takes (file bytes, media type, prompt) and returns the model's raw text.
Reader = Callable[[bytes, str, str], str]


class LineItem(BaseModel):
    description: str
    quantity: Decimal = Decimal(1)
    unit_price: Decimal | None = None
    amount: Decimal


class Invoice(BaseModel):
    vendor: str
    invoice_number: str
    invoice_date: date
    due_date: date | None = None
    currency: str = "USD"
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: Decimal | None = None
    tax: Decimal = Decimal(0)
    total: Decimal


class Result(BaseModel):
    file: str
    invoice: Invoice | None = None
    issues: list[str] = Field(default_factory=list)

    @property
    def needs_review(self) -> bool:
        return bool(self.issues)


TOLERANCE = Decimal("0.02")


def check_math(inv: Invoice) -> list[str]:
    """The LLM reads, code checks. Catches misreads and invoices that genuinely don't add up."""
    issues = []
    for i, item in enumerate(inv.line_items, 1):
        if item.unit_price is not None and abs(item.quantity * item.unit_price - item.amount) > TOLERANCE:
            issues.append(f"line {i}: {item.quantity} × {item.unit_price} ≠ {item.amount}")
    items_sum = sum((it.amount for it in inv.line_items), Decimal(0))
    if inv.line_items and inv.subtotal is not None and abs(items_sum - inv.subtotal) > TOLERANCE:
        issues.append(f"line items sum to {items_sum}, subtotal says {inv.subtotal}")
    base = inv.subtotal if inv.subtotal is not None else items_sum
    if abs(base + inv.tax - inv.total) > TOLERANCE:
        issues.append(f"subtotal {base} + tax {inv.tax} ≠ total {inv.total}")
    if inv.due_date and inv.due_date < inv.invoice_date:
        issues.append("due date is before invoice date")
    return issues


def anthropic_reader(model: str | None = None) -> Reader:
    import anthropic

    client = anthropic.Anthropic()
    model = model or os.getenv("LLM_MODEL", "claude-sonnet-4-5")

    def read(data: bytes, media_type: str, prompt: str) -> str:
        kind = "document" if media_type == "application/pdf" else "image"
        block = {"type": kind, "source": {"type": "base64", "media_type": media_type,
                                          "data": base64.standard_b64encode(data).decode()}}
        msg = client.messages.create(model=model, max_tokens=2000,
                                     messages=[{"role": "user", "content": [block, {"type": "text", "text": prompt}]}])
        return msg.content[0].text

    return read


def extract(path: Path, reader: Reader, seen_numbers: set[tuple[str, str]] | None = None) -> Result:
    media = MEDIA_TYPES.get(path.suffix.lower())
    if not media:
        return Result(file=path.name, issues=[f"unsupported file type {path.suffix}"])
    try:
        raw = reader(path.read_bytes(), media, PROMPT)
        inv = Invoice(**json.loads(raw[raw.find("{") : raw.rfind("}") + 1]))
    except Exception as e:
        return Result(file=path.name, issues=[f"could not read invoice: {type(e).__name__}"])
    issues = check_math(inv)
    if seen_numbers is not None:
        key = (inv.vendor.strip().lower(), inv.invoice_number.strip())
        if key in seen_numbers:
            issues.append("possible duplicate: same vendor and invoice number already processed")
        seen_numbers.add(key)
    return Result(file=path.name, invoice=inv, issues=issues)
