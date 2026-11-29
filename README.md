# AI Invoice Parser → Excel

![cover](docs/cover.png)

Drop a folder of supplier invoices (PDF, PNG, JPG — scanned or digital, any layout) and get a clean
Excel workbook in minutes. AI reads the documents; **code double-checks every number**, so bad reads and
invoices that don't add up are flagged instead of silently landing in your books.

## What it does
- **Reads any layout** — no templates or per-vendor rules; works on scans and photos.
- **Extracts** vendor, invoice #, dates, currency, line items, subtotal, tax, total.
- **Verifies the math** — qty × price per line, line items vs subtotal, subtotal + tax vs total, due date sanity.
- **Catches duplicates** — same vendor + invoice number processed twice.
- **Excel output** — summary sheet + line-items sheet; anything that needs a human is highlighted yellow with the reason.
- **Never crashes the batch** — unreadable files are listed for review, the rest are processed.

## Example
```
$ python cli.py ./november_invoices -o november.xlsx
✅ acme_1001.pdf
✅ cloudhost_nov.png
⚠️  printshop_88.pdf — subtotal 420.00 + tax 84.00 ≠ total 540.00
⚠️  acme_1001_copy.pdf — possible duplicate: same vendor and invoice number already processed

4 invoices → november.xlsx (2 need review)
```

## Why "AI reads, code checks"
LLMs are excellent at reading messy documents but can misread a digit. Accounting can't tolerate that,
so every extracted figure is validated arithmetically and anything inconsistent goes to a person.

## Run it
```bash
cp .env.example .env     # add ANTHROPIC_API_KEY
pip install -r requirements.txt
python cli.py path/to/invoices -o invoices.xlsx
```

## Tests
```bash
pip install pytest && pytest -q
```
Math checks, duplicate detection, failure handling and the Excel output are tested with a fake reader — no API key needed.

## Extending for a client
Push rows to QuickBooks / Xero / Google Sheets instead of Excel, watch an email inbox or Drive folder for
new invoices, add vendor-specific GL codes, or approve invoices from Slack.
