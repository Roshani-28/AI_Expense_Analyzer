import numpy as np
from sklearn.linear_model import LinearRegression


# ==========================================
# MONTHLY EXPENSE PREDICTION
# ==========================================

def predict_expense(monthly_expenses):

    # Kamit kami 3 mahinyanche data pahije
    if len(monthly_expenses) < 3:
        return None

    x = np.array(
        range(len(monthly_expenses))
    ).reshape(-1, 1)

    y = np.array(
        monthly_expenses,
        dtype=float
    )

    model = LinearRegression()
    model.fit(x, y)

    next_month = np.array(
        [[len(monthly_expenses)]]
    )

    prediction = model.predict(next_month)[0]

    # Expense kadhi minus nasto
    return max(0.0, float(prediction))


# ==========================================
# UNUSUAL EXPENSE DETECTION (IQR METHOD)
# ==========================================

def unusual_limit(expenses):
    """Upper limit: ya rakkamepeksha jast expense 'unusual' mhanun gantat."""

    if len(expenses) < 5:
        return None

    values = np.array(expenses, dtype=float)

    q1, q3 = np.percentile(values, [25, 75])
    iqr = q3 - q1

    return float(q3 + 1.5 * iqr)


def detect_unusual_expenses(expenses):
    """Junhi function: fakt unusual rakkama (amounts) parat karte."""

    limit = unusual_limit(expenses)

    if limit is None:
        return []

    return [float(v) for v in expenses if float(v) > limit]


def detect_unusual_transactions(transactions):
    """
    Navin function: purn transaction parat karte.

    transactions = database.get_transactions(uid) chi list
    (id, user_id, type, amount, category, description, date)

    Return: (limit, unusual_rows)
    unusual_rows = unusual Expense transactions, mothya pasun lahan
    """

    expense_rows = [t for t in transactions if t[2] == "Expense"]

    limit = unusual_limit([float(t[3]) for t in expense_rows])

    if limit is None:
        return None, []

    unusual = [t for t in expense_rows if float(t[3]) > limit]
    unusual.sort(key=lambda t: float(t[3]), reverse=True)

    return limit, unusual