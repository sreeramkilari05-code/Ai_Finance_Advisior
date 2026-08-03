"""Normalization for common Indian bank statement CSV layouts."""
import csv
import hashlib
import io
import re
from datetime import datetime
from typing import Any
from .categorizer import categorize

DATE_COLUMNS = ("date", "txn date", "transaction date", "value date", "transactiondate", "date & time")
DESCRIPTION_COLUMNS = ("description", "narration", "particulars", "remarks", "transaction details", "transaction description")
DEBIT_COLUMNS = ("debit", "withdrawal amt.", "withdrawal", "debit amount", "dr amount", "amount debit")
CREDIT_COLUMNS = ("credit", "deposit amt.", "deposit", "credit amount", "cr amount", "amount credit")
AMOUNT_COLUMNS = ("amount", "transaction amount", "txn amount", "amount (inr)")
TYPE_COLUMNS = ("dr/cr", "cr/dr", "type", "transaction type", "debit/credit", "debit credit")
REFERENCE_COLUMNS = ("reference no", "reference number", "cheque no", "chq/ref no", "utr no", "transaction id")
PAYMENT_COLUMNS = ("payment method", "mode", "channel")


def _clean(value: Any) -> str:
    return str(value or "").replace("\ufeff", "").strip()


def _header_map(fieldnames: list[str]) -> dict[str, str]:
    return {re.sub(r"\s+", " ", _clean(header).lower()): header for header in fieldnames}


def _first(headers: dict[str, str], choices: tuple[str, ...]) -> str | None:
    return next((headers[name] for name in choices if name in headers), None)


def _number(value: Any) -> float:
    text = _clean(value).replace(",", "").replace("₹", "").replace("INR", "").strip()
    if not text or text in {"-", "--", "nan"}:
        return 0.0
    negative = text.startswith("(") and text.endswith(")")
    text = re.sub(r"\b(?:DR|CR)\b", "", text, flags=re.IGNORECASE).strip("()").strip()
    value = float(text)
    return -abs(value) if negative else value


def _parse_timestamp(value: Any) -> datetime:
    text = _clean(value)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError(f"Unsupported date: {text}")


def _transaction_type(description: str, signed_amount: float) -> str:
    text = description.lower()
    if any(word in text for word in ("refund", "reversal", "cashback")):
        return "Refund"
    if any(word in text for word in ("sip", "mutual fund", "zerodha", "groww", "investment", "demat")):
        return "Investment"
    if any(word in text for word in ("loan disbursal", "loan credit", "personal loan")):
        return "Loan"
    if any(word in text for word in ("transfer", "imps", "neft", "rtgs", "upi/", "upi-")):
        return "Transfer"
    if any(word in text for word in ("zomato", "swiggy", "uber", "ola", "emi", "rent", "coffee", "grocery", "dmart", "electricity", "bill payment", "netflix", "amazon", "flipkart")):
        return "Expense"
    if any(word in text for word in ("salary", "payroll", "interest credit", "dividend")):
        return "Income"
    return "Income" if signed_amount > 0 else "Expense"


def _signed_amount(row: dict[str, Any], headers: dict[str, str]) -> tuple[float, float]:
    debit, credit, amount, indicator = (_first(headers, values) for values in (DEBIT_COLUMNS, CREDIT_COLUMNS, AMOUNT_COLUMNS, TYPE_COLUMNS))
    debit_value, credit_value = _number(row.get(debit)) if debit else 0, _number(row.get(credit)) if credit else 0
    if credit_value or debit_value:
        original = credit_value if credit_value else debit_value
        return (abs(credit_value) - abs(debit_value), abs(original))
    if not amount:
        raise ValueError("CSV needs an amount column or separate debit/credit columns.")
    raw = _number(row.get(amount))
    direction = _clean(row.get(indicator)).upper() if indicator else ""
    if direction in {"DR", "D", "DEBIT", "WITHDRAWAL"}:
        return -abs(raw), abs(raw)
    if direction in {"CR", "C", "CREDIT", "DEPOSIT"}:
        return abs(raw), abs(raw)
    return raw, abs(raw)


def _payment_method(description: str) -> str:
    text = description.lower()
    if "upi" in text: return "UPI"
    if "card" in text or "pos" in text: return "Card"
    if "cash" in text: return "Cash"
    if "neft" in text: return "NEFT"
    if "imps" in text: return "IMPS"
    if "rtgs" in text: return "RTGS"
    return "Bank transfer" if "transfer" in text else ""


def parse_statement(content: bytes) -> list[dict]:
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("The CSV has no header row.")
    headers = _header_map(reader.fieldnames)
    date_column, description_column = _first(headers, DATE_COLUMNS), _first(headers, DESCRIPTION_COLUMNS)
    if not date_column or not description_column:
        raise ValueError("CSV needs a date column and a description/narration column.")
    rows = []
    for row in reader:
        if not any(_clean(value) for value in row.values()):
            continue
        timestamp = _parse_timestamp(row[date_column])
        description = _clean(row[description_column])
        signed, original = _signed_amount(row, headers)
        tx_type = _transaction_type(description, signed)
        # A few bank exports provide a bare, unsigned amount column. For
        # unmistakable merchant narrations, normalize its direction instead
        # of misleading the portfolio as income.
        if signed > 0 and tx_type in {"Expense", "Investment"}:
            signed = -signed
        category = categorize(description, signed)
        fingerprint = f"{timestamp.isoformat()}|{description.lower()}|{original:.2f}|{signed:.2f}"
        reference_column, payment_column = _first(headers, REFERENCE_COLUMNS), _first(headers, PAYMENT_COLUMNS)
        payment_method = _clean(row.get(payment_column)) if payment_column else _payment_method(description)
        direction = "credit" if signed > 0 else "debit"
        explanation = f"Classified as {tx_type} from {direction} direction and transaction narration."
        rows.append({"date": timestamp.date(), "transaction_at": timestamp if timestamp.time().isoformat() != "00:00:00" else None, "description": description, "merchant": description, "payment_method": payment_method, "reference_number": _clean(row.get(reference_column)) if reference_column else "", "ai_explanation": explanation, "notes": "", "amount": signed, "original_amount": original, "transaction_type": tx_type, "category": category, "import_hash": hashlib.sha256(fingerprint.encode()).hexdigest()})
    return rows
