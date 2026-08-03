from datetime import date
from types import SimpleNamespace
from app.services.virtual_accounts import virtual_accounts


def test_virtual_accounts_split_income_and_record_usage():
    items = [
        SimpleNamespace(amount=100000, date=date(2026, 7, 1), transaction_type="Income"),
        SimpleNamespace(amount=-35000, date=date(2026, 7, 2), transaction_type="Expense"),
        SimpleNamespace(amount=-10000, date=date(2026, 7, 3), transaction_type="Investment"),
    ]
    result = virtual_accounts(items)
    income, spend, invest = result["accounts"]
    assert income["allocated"] == 100000
    assert spend["allocated"] == 60000
    assert spend["spent"] == 35000
    assert invest["allocated"] == 40000
    assert invest["spent"] == 10000
