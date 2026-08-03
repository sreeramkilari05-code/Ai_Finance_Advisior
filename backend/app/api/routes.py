import csv
import io
from collections import defaultdict
from datetime import date
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Transaction
from ..schemas import DashboardSummary, TransactionOut, TransactionPage, TransactionUpdate, VirtualAccountsOut
from ..services.statement_import import parse_uploaded_statement
from ..services.health_score import calculate_health_score
from ..services.virtual_accounts import virtual_accounts

router = APIRouter(prefix="/api")


def _transaction_statement(search: str | None = None, transaction_type: str | None = None, category: str | None = None, payment_method: str | None = None, date_from: date | None = None, date_to: date | None = None, min_amount: float | None = None, max_amount: float | None = None):
    statement = select(Transaction)
    if search:
        statement = statement.where(or_(Transaction.description.ilike(f"%{search}%"), Transaction.merchant.ilike(f"%{search}%"), Transaction.category.ilike(f"%{search}%")))
    if transaction_type:
        statement = statement.where(Transaction.transaction_type == transaction_type)
    if category:
        statement = statement.where(Transaction.category == category)
    if payment_method:
        statement = statement.where(Transaction.payment_method == payment_method)
    if date_from:
        statement = statement.where(Transaction.date >= date_from)
    if date_to:
        statement = statement.where(Transaction.date <= date_to)
    if min_amount is not None:
        statement = statement.where(func.abs(Transaction.amount) >= min_amount)
    if max_amount is not None:
        statement = statement.where(func.abs(Transaction.amount) <= max_amount)
    return statement


def _filtered_transactions(db: Session, search: str | None = None, transaction_type: str | None = None, category: str | None = None, payment_method: str | None = None, date_from: date | None = None, date_to: date | None = None, min_amount: float | None = None, max_amount: float | None = None, sort: str = "date", direction: str = "desc") -> list[Transaction]:
    statement = _transaction_statement(search, transaction_type, category, payment_method, date_from, date_to, min_amount, max_amount)
    sort_column = {"date": Transaction.date, "amount": Transaction.amount, "merchant": Transaction.merchant, "description": Transaction.description, "category": Transaction.category}.get(sort, Transaction.date)
    return db.scalars(statement.order_by(desc(sort_column) if direction.lower() == "desc" else asc(sort_column), desc(Transaction.id))).all()


@router.get("/transactions", response_model=TransactionPage)
def transactions(search: str | None = None, transaction_type: str | None = None, category: str | None = None, payment_method: str | None = None, date_from: date | None = None, date_to: date | None = None, min_amount: float | None = None, max_amount: float | None = None, sort: str = "date", direction: str = "desc", page: int = Query(1, ge=1), page_size: int = Query(50, ge=10, le=100), db: Session = Depends(get_db)):
    statement = _transaction_statement(search, transaction_type, category, payment_method, date_from, date_to, min_amount, max_amount)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    sort_column = {"date": Transaction.date, "amount": Transaction.amount, "merchant": Transaction.merchant, "description": Transaction.description, "category": Transaction.category}.get(sort, Transaction.date)
    items = db.scalars(statement.order_by(desc(sort_column) if direction.lower() == "desc" else asc(sort_column), desc(Transaction.id)).offset((page - 1) * page_size).limit(page_size)).all()
    return TransactionPage(items=items, total=total, page=page, page_size=page_size)


@router.patch("/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction(transaction_id: int, payload: TransactionUpdate, db: Session = Depends(get_db)):
    item = db.get(Transaction, transaction_id)
    if not item:
        raise HTTPException(404, "Transaction not found.")
    if payload.category is not None:
        item.category = payload.category.strip()[:80] or "Other"
    if payload.notes is not None:
        item.notes = payload.notes.strip()[:1000]
    db.commit()
    db.refresh(item)
    return item


@router.post("/transactions/import")
async def import_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename:
        raise HTTPException(400, "Please choose a statement file.")
    try:
        rows = parse_uploaded_statement(file.filename, await file.read())
    except (UnicodeDecodeError, ValueError) as error:
        raise HTTPException(400, str(error)) from error
    if not rows:
        raise HTTPException(400, "No transactions found in this CSV.")
    hashes = [row["import_hash"] for row in rows]
    existing = set(db.scalars(select(Transaction.import_hash).where(Transaction.import_hash.in_(hashes))).all())
    new_rows = [row for row in rows if row["import_hash"] not in existing]
    db.add_all([Transaction(**row) for row in new_rows])
    db.commit()
    return {"imported": len(new_rows), "duplicates_skipped": len(rows) - len(new_rows)}


@router.delete("/transactions")
def clear_transactions(db: Session = Depends(get_db)):
    """Temporary testing endpoint; remove before enabling multi-user accounts."""
    deleted = db.query(Transaction).delete()
    db.commit()
    return {"deleted": deleted}


@router.get("/virtual-accounts", response_model=VirtualAccountsOut)
def get_virtual_accounts(db: Session = Depends(get_db)):
    return virtual_accounts(db.scalars(select(Transaction)).all())


@router.get("/transactions/export")
def export_transactions(format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"), search: str | None = None, transaction_type: str | None = None, category: str | None = None, payment_method: str | None = None, date_from: date | None = None, date_to: date | None = None, min_amount: float | None = None, max_amount: float | None = None, db: Session = Depends(get_db)):
    items = _filtered_transactions(db, search, transaction_type, category, payment_method, date_from, date_to, min_amount, max_amount)
    headers = ["Date", "Time", "Description", "Type", "Category", "Original Amount", "Normalized Amount"]
    rows = [[item.date.strftime("%d %b %Y"), item.transaction_at.strftime("%H:%M:%S") if item.transaction_at else "", item.description, item.transaction_type, item.category, item.original_amount, item.amount] for item in items]
    if format == "csv":
        output = io.StringIO(); writer = csv.writer(output); writer.writerow(headers); writer.writerows(rows)
        return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=transactions.csv"})
    if format == "xlsx":
        from openpyxl import Workbook
        output = io.BytesIO(); book = Workbook(); sheet = book.active; sheet.title = "Transactions"; sheet.append(headers)
        for row in rows: sheet.append(row)
        book.save(output)
        return Response(output.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=transactions.xlsx"})
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    output = io.BytesIO(); pdf = canvas.Canvas(output, pagesize=A4); y = 800; pdf.setFont("Helvetica-Bold", 12); pdf.drawString(36, y, "Ledgerly transactions"); y -= 24; pdf.setFont("Helvetica", 8)
    for row in rows:
        pdf.drawString(36, y, f"{row[0]}  |  {row[2][:45]}  |  {row[3]}  |  ₹{row[-1]:,.2f}"); y -= 14
        if y < 36: pdf.showPage(); y = 800; pdf.setFont("Helvetica", 8)
    pdf.save()
    return Response(output.getvalue(), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=transactions.pdf"})


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard(db: Session = Depends(get_db)):
    items = db.scalars(select(Transaction)).all()
    income = sum(t.amount for t in items if t.amount > 0)
    expenses = sum(t.amount for t in items if t.amount < 0)
    by_category = defaultdict(float); by_month = defaultdict(lambda: {"income": 0.0, "expenses": 0.0})
    for t in items:
        if t.amount < 0: by_category[t.category] += abs(t.amount)
        month = t.date.strftime("%b"); by_month[month]["income" if t.amount > 0 else "expenses"] += abs(t.amount)
    return DashboardSummary(balance=income + expenses, income=income, expenses=abs(expenses), transaction_count=len(items), spending_by_category=[{"name": k, "value": round(v, 2)} for k, v in by_category.items()], monthly_cashflow=[{"month": k, **v} for k, v in by_month.items()], health=calculate_health_score(items))
