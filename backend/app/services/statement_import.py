"""File-format adapters around the transaction normalizer."""
import csv
import io
import re
from pathlib import Path
from pypdf import PdfReader
from openpyxl import load_workbook
from .csv_import import parse_statement


def parse_uploaded_statement(filename: str, content: bytes) -> list[dict]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return parse_statement(content)
    if suffix in {".xlsx", ".xlsm"}:
        return _parse_excel(content)
    if suffix == ".pdf":
        return _parse_pdf(content)
    raise ValueError("Upload a CSV, Excel (.xlsx), or text-based PDF statement.")


def _parse_excel(content: bytes) -> list[dict]:
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.active
    raw = list(sheet.iter_rows(values_only=True))
    if not raw:
        raise ValueError("The Excel statement is empty.")
    output = io.StringIO()
    writer = csv.writer(output)
    for row in raw:
        writer.writerow(["" if value is None else value for value in row])
    return parse_statement(output.getvalue().encode())


def _parse_pdf(content: bytes) -> list[dict]:
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    if not text.strip():
        raise ValueError("This PDF has no selectable text. Please upload the bank CSV/Excel export instead.")
    # Supports the common exported layout: Date | Narration | Debit | Credit
    records = []
    for line in text.splitlines():
        date_match = re.match(r"^\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\s+(.+?)\s+([\d,]+(?:\.\d{1,2})?)\s*(DR|CR)\s*$", line, re.I)
        if date_match:
            date, narration, amount, direction = date_match.groups()
            records.append([date, narration, amount, direction.upper()])
    if not records:
        raise ValueError("Could not recognize transaction rows in this PDF. Export the statement as CSV or Excel from your bank for the most reliable import.")
    output = io.StringIO(); writer = csv.writer(output); writer.writerow(["Date", "Narration", "Amount", "Dr/Cr"]); writer.writerows(records)
    return parse_statement(output.getvalue().encode())
