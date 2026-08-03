"""Transparent, deterministic Financial Health Score calculations."""
from collections import defaultdict
from ..models import Transaction


def calculate_health_score(items: list[Transaction]) -> dict:
    if not items:
        return {"score": 0, "breakdown": [{"name": name, "score": 0, "detail": "Import transactions to calculate this."} for name in ("Income Stability", "Savings Rate", "Budget Control", "Emergency Fund", "Investment Progress", "Debt Health")]}

    income = sum(item.amount for item in items if item.amount > 0)
    expenses = abs(sum(item.amount for item in items if item.amount < 0))
    balance = income - expenses
    monthly_income = defaultdict(float)
    for item in items:
        if item.amount > 0:
            monthly_income[item.date.strftime("%Y-%m")] += item.amount
    stable_months = sum(value > 0 for value in monthly_income.values())
    income_stability = min(100, round(45 + (stable_months / max(len(monthly_income), 1)) * 55))
    savings_rate = max(0, min(100, round((balance / income) * 100))) if income else 0
    expense_ratio = expenses / income if income else 1
    budget_control = max(0, min(100, round((1 - max(0, expense_ratio - .5) / .5) * 100)))
    monthly_expenses = expenses / max(len({item.date.strftime("%Y-%m") for item in items}), 1)
    emergency_fund = max(0, min(100, round((max(balance, 0) / max(monthly_expenses * 3, 1)) * 100)))
    investments = abs(sum(item.amount for item in items if item.transaction_type == "Investment"))
    investment_progress = max(0, min(100, round((investments / max(income * .15, 1)) * 100)))
    debt_payments = abs(sum(item.amount for item in items if "loan" in item.description.lower() or "emi" in item.description.lower()))
    debt_health = max(0, min(100, round((1 - debt_payments / max(income * .3, 1)) * 100)))
    breakdown = [
        {"name": "Income Stability", "score": income_stability, "detail": f"Income recorded in {stable_months} month(s)."},
        {"name": "Savings Rate", "score": savings_rate, "detail": f"You retained {max(0, balance / income * 100) if income else 0:.0f}% of recorded income."},
        {"name": "Budget Control", "score": budget_control, "detail": "Based on expenses relative to income."},
        {"name": "Emergency Fund", "score": emergency_fund, "detail": "Based on net balance against three months of spending."},
        {"name": "Investment Progress", "score": investment_progress, "detail": "Based on recorded investment contributions."},
        {"name": "Debt Health", "score": debt_health, "detail": "Based on recorded EMI and loan payments."},
    ]
    return {"score": round(sum(row["score"] for row in breakdown) / len(breakdown)), "breakdown": breakdown}
