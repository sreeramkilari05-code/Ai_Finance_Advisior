"""AI adapter. Business code calls categorize(), never an AI provider directly."""
from ..config import settings

CATEGORIES = ["Food & Dining", "Transport", "Shopping", "Bills & Utilities", "Entertainment", "Income", "Health", "Other"]
KEYWORDS = {
    "Food & Dining": ["restaurant", "cafe", "coffee", "grocery", "swiggy", "zomato", "freshmart", "dmart"],
    "Transport": ["uber", "ola", "metro", "fuel", "petrol"],
    "Shopping": ["amazon", "flipkart", "store"],
    "Bills & Utilities": ["electricity", "utility", "mobile", "internet", "rent", "emi", "loan"],
    "Entertainment": ["netflix", "spotify", "movie", "prime"],
    "Health": ["pharmacy", "hospital", "doctor"],
    "Income": ["salary", "freelance", "refund", "payment received"],
}


def categorize(description: str, amount: float) -> str:
    """Use OpenAI when configured, with a deterministic offline fallback."""
    if settings.openai_api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            response = client.chat.completions.create(
                model=settings.openai_model,
                temperature=0,
                messages=[
                    {"role": "system", "content": f"Classify bank transactions into exactly one of: {', '.join(CATEGORIES)}. Reply with only the category name."},
                    {"role": "user", "content": f"Description: {description}\nAmount: {amount}"},
                ],
            )
            category = (response.choices[0].message.content or "").strip()
            if category in CATEGORIES:
                return category
        except Exception:
            # Imports remain usable during local development if the AI provider is unavailable.
            pass
    value = description.lower()
    for category, words in KEYWORDS.items():
        if any(word in value for word in words):
            return category
    return "Income" if amount > 0 else "Other"
