"""Virtual account allocations inspired by the Income / Spend-it / Invest-it method."""
from collections import defaultdict
from ..models import Transaction

SPEND_ALLOCATION = 0.60


def _month_summary(items: list[Transaction]) -> dict[str, dict[str, float]]:
    months = defaultdict(lambda: {"income": 0.0, "spend": 0.0, "invest": 0.0})
    for item in items:
        month = item.date.strftime("%Y-%m")
        if item.amount > 0:
            months[month]["income"] += item.amount
        elif item.transaction_type == "Investment":
            months[month]["invest"] += abs(item.amount)
        elif item.amount < 0:
            months[month]["spend"] += abs(item.amount)
    return months


def _account(name: str, allocated: float, spent: float, color: str) -> dict:
    return {"name": name, "allocated": round(allocated, 2), "spent": round(spent, 2), "remaining": round(allocated - spent, 2), "usage": round(min(100, spent / allocated * 100), 1) if allocated else 0, "color": color}


def virtual_accounts(items: list[Transaction]) -> dict:
    months = _month_summary(items)
    current_month = max(months, default="")
    current = months.get(current_month, {"income": 0, "spend": 0, "invest": 0})

    def accounts(summary: dict[str, float]) -> list[dict]:
        income = summary["income"]
        spend_allocation = income * SPEND_ALLOCATION
        invest_allocation = income - spend_allocation
        return [
            _account("Income Account", income, spend_allocation + invest_allocation, "emerald"),
            _account("Spend-it Account", spend_allocation, summary["spend"], "blue"),
            _account("Invest-it Account", invest_allocation, summary["invest"], "violet"),
        ]

    history = [{"month": month, "accounts": accounts(summary)} for month, summary in sorted(months.items(), reverse=True)]
    return {"month": current_month, "accounts": accounts(current), "history": history}
