from datetime import date
from types import SimpleNamespace
from app.services.health_score import calculate_health_score


def test_health_score_returns_all_six_components():
    rows = [
        SimpleNamespace(amount=100000, date=date(2026, 7, 1), transaction_type="Income", description="Salary"),
        SimpleNamespace(amount=-45000, date=date(2026, 7, 2), transaction_type="Expense", description="Rent and food"),
        SimpleNamespace(amount=-10000, date=date(2026, 7, 3), transaction_type="Investment", description="Mutual fund SIP"),
        SimpleNamespace(amount=-5000, date=date(2026, 7, 4), transaction_type="Expense", description="Car EMI"),
    ]
    result = calculate_health_score(rows)
    assert 0 <= result["score"] <= 100
    assert [item["name"] for item in result["breakdown"]] == ["Income Stability", "Savings Rate", "Budget Control", "Emergency Fund", "Investment Progress", "Debt Health"]
