from app.services.csv_import import parse_statement
from app.services.statement_import import parse_uploaded_statement
from io import BytesIO
from openpyxl import Workbook


def test_hdfc_style_debit_credit_statement_normalizes_signs_and_types():
    statement = """Txn Date,Narration,Withdrawal Amt.,Deposit Amt.
15/07/2026,ZOMATO FOOD ORDER,450,
14/07/2026,SALARY TECHCORP,,85000
10/07/2026,UBER RIDE,250,
08/07/2026,HDFC CAR EMI,12500,
05/07/2026,LANDLORD RENT,25000,
03/07/2026,MF SIP INVESTMENT,5000,
02/07/2026,REFUND FROM AMAZON,,799
01/07/2026,UPI/TRANSFER TO SAVINGS,1000,
"""
    rows = parse_statement(statement.encode())
    assert [row["amount"] for row in rows] == [-450, 85000, -250, -12500, -25000, -5000, 799, -1000]
    assert [row["transaction_type"] for row in rows] == ["Expense", "Income", "Expense", "Expense", "Expense", "Investment", "Refund", "Transfer"]
    assert rows[0]["category"] == "Food & Dining"
    assert rows[3]["category"] == "Bills & Utilities"
    assert all(row["original_amount"] >= 0 for row in rows)


def test_cr_dr_and_signed_amount_formats_are_understood():
    statement = """Date & Time,Transaction Details,Amount,Dr/Cr
23/08/2026 10:30:00,Salary payment,50000,CR
23/08/2026 12:45:00,Uber trip,199,DR
24/08/2026 09:15:00,Card refund,-300,
"""
    rows = parse_statement(statement.encode())
    assert [row["amount"] for row in rows] == [50000, -199, -300]
    assert rows[0]["transaction_at"].hour == 10
    assert rows[2]["transaction_type"] == "Refund"


def test_import_hash_is_stable_for_duplicate_detection():
    statement = b"date,description,amount\n2026-08-23,Salary,50000\n"
    assert parse_statement(statement)[0]["import_hash"] == parse_statement(statement)[0]["import_hash"]


def test_unsigned_legacy_amounts_use_unambiguous_merchant_direction():
    statement = b"date,description,amount\n2026-08-23,Zomato food order,450\n2026-08-23,Salary payroll,85000\n"
    rows = parse_statement(statement)
    assert [(row["amount"], row["transaction_type"]) for row in rows] == [(-450, "Expense"), (85000, "Income")]


def test_excel_statement_uses_the_same_normalization_pipeline():
    book = Workbook(); sheet = book.active
    sheet.append(["Txn Date", "Narration", "Withdrawal Amt.", "Deposit Amt."])
    sheet.append(["23/08/2026", "Zomato", 450, None])
    stream = BytesIO(); book.save(stream)
    row = parse_uploaded_statement("statement.xlsx", stream.getvalue())[0]
    assert row["amount"] == -450
    assert row["merchant"] == "Zomato"
