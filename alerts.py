import streamlit as st
import smtplib
from datetime import date, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import ai_engin
import database


# =========================================================
# USER PREFERENCES (saved in the user_settings table)
# =========================================================

NUMBER_DEFAULTS = {
    "high_expense_limit": 5000,
    "budget_warn_pct": 80,
    "savings_target_pct": 20,
    "inactivity_days": 5,
}

TOGGLE_KEYS = [
    "notify_budget",
    "notify_high_expense",
    "notify_unusual",
    "notify_goals",
    "notify_insights",
    "notify_reminders",
]

# alert type -> (icon, streamlit message style)
NOTIFICATION_STYLES = {
    "Budget Exceeded": ("🚨", "error"),
    "High Expense": ("🚨", "error"),
    "Unusual Expense": ("🚨", "error"),
    "Budget Warning": ("⚠️", "warning"),
    "Spending Increase": ("📈", "warning"),
    "Reminder": ("⏰", "warning"),
    "Savings Target Missed": ("🎯", "warning"),
    "Savings Goal Completed": ("🎉", "success"),
    "Goal Progress": ("🎯", "success"),
    "Savings Target Met": ("🏆", "success"),
    "Spending Decrease": ("📉", "success"),
    "Spending Insight": ("💡", "info"),
    "Weekly Summary": ("🗓️", "info"),
    "Welcome": ("👋", "info"),
    "Test Alert": ("🔔", "info"),
}

WARNING_TYPES = [
    "Budget Exceeded", "Budget Warning", "High Expense",
    "Unusual Expense", "Spending Increase", "Reminder",
    "Savings Target Missed",
]


def get_prefs(user_id):
    saved = database.get_all_user_settings(user_id)

    prefs = {}

    for key, default in NUMBER_DEFAULTS.items():
        try:
            prefs[key] = float(saved.get(key, default))
        except ValueError:
            prefs[key] = float(default)

    for key in TOGGLE_KEYS:
        prefs[key] = saved.get(key, "1") == "1"

    return prefs


def save_prefs(user_id, prefs):
    for key, value in prefs.items():
        if key in TOGGLE_KEYS:
            value = "1" if value else "0"

        database.set_user_setting(user_id, key, value)


def _toggle_on(user_id, key):
    return database.get_user_setting(user_id, key, "1") == "1"


# =========================================================
# SENDING / SAVING ALERTS
# =========================================================

def send_email(receiver_email, subject, message):
    """Send email using credentials stored in Streamlit secrets."""

    try:
        sender_email = st.secrets["EMAIL_ADDRESS"]
        app_password = st.secrets["EMAIL_APP_PASSWORD"]

        if not receiver_email:
            return False

        email_message = MIMEMultipart()
        email_message["From"] = sender_email
        email_message["To"] = receiver_email
        email_message["Subject"] = subject
        email_message.attach(MIMEText(message, "plain"))

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.starttls()
            server.login(sender_email, app_password)
            server.send_message(email_message)

        return True

    except Exception:
        return False


def create_alert(user_id, receiver_email, alert_key,
                 alert_type, message, subject=None, send_mail=True):
    """
    Save an alert once, preventing repeated alerts on Streamlit reruns.
    Website notification is always saved. Email is attempted only for
    important alerts (send_mail=True) and only if configured.
    """

    if database.notification_exists(user_id, alert_key):
        return False

    email_sent = False

    if send_mail and receiver_email:
        email_sent = send_email(
            receiver_email,
            subject or alert_type,
            message
        )

    channel = "Website + Email" if email_sent else "Website"

    return database.add_notification(
        user_id,
        alert_key,
        alert_type,
        message,
        channel
    )


# =========================================================
# EVENT ALERTS (budget, high expense, goal completed)
# =========================================================

def check_budget_alert(user_id, receiver_email, month, warn_pct=None):

    if not _toggle_on(user_id, "notify_budget"):
        return None

    if warn_pct is None:
        warn_pct = float(
            database.get_user_setting(user_id, "budget_warn_pct", 80)
        )

    budget = database.get_monthly_budget(user_id, month)
    expense = database.get_monthly_total_expense(user_id, month)

    if budget <= 0:
        return None

    percentage = (expense / budget) * 100

    if percentage >= 100:
        alert_key = f"budget_{month}_100"
        alert_type = "Budget Exceeded"
        message = (
            f"Your monthly budget for {month} has been exceeded. "
            f"Budget: ₹{budget:,.2f}; Expense: ₹{expense:,.2f}."
        )

    elif percentage >= warn_pct:
        alert_key = f"budget_{month}_warn"
        alert_type = "Budget Warning"
        message = (
            f"You have used {percentage:.1f}% of your monthly budget "
            f"for {month}. Budget: ₹{budget:,.2f}; "
            f"Expense: ₹{expense:,.2f}."
        )

    else:
        return None

    if create_alert(
        user_id,
        receiver_email,
        alert_key,
        alert_type,
        message,
        f"SpendWise: {alert_type}"
    ):
        return message

    return None


def check_high_expense(user_id, receiver_email,
                       transaction_id, amount, limit=None):

    if not _toggle_on(user_id, "notify_high_expense"):
        return None

    if limit is None:
        limit = float(
            database.get_user_setting(user_id, "high_expense_limit", 5000)
        )

    if float(amount) < float(limit):
        return None

    alert_key = f"high_expense_transaction_{transaction_id}"
    message = (
        f"A high expense of ₹{float(amount):,.2f} was recorded "
        f"in your SpendWise account."
    )

    if create_alert(
        user_id,
        receiver_email,
        alert_key,
        "High Expense",
        message,
        "SpendWise: High Expense Alert"
    ):
        return message

    return None


def check_savings_goal_alert(user_id, receiver_email,
                             goal_id, goal_name,
                             target_amount, saved_amount):

    if not _toggle_on(user_id, "notify_goals"):
        return None

    if float(saved_amount) < float(target_amount):
        return None

    alert_key = f"savings_goal_completed_{goal_id}"
    message = (
        f"Congratulations! You completed your savings goal "
        f"'{goal_name}' of ₹{float(target_amount):,.2f}."
    )

    if create_alert(
        user_id,
        receiver_email,
        alert_key,
        "Savings Goal Completed",
        message,
        "SpendWise: Savings Goal Completed"
    ):
        return message

    return None


# =========================================================
# AUTOMATIC ALERTS (checked when the app opens / data changes)
# =========================================================

def _money(value):
    return f"₹{float(value):,.0f}"


def run_auto_checks(user_id, receiver_email):
    """
    Looks at the user's data and creates smart notifications.
    Every notification has a unique key, so each one is created once.
    Returns the number of new notifications.
    """

    prefs = get_prefs(user_id)
    today = date.today()
    this_month = today.strftime("%Y-%m")
    before = len(database.get_notifications(user_id))

    def add(key, kind, message):
        create_alert(
            user_id, receiver_email, key, kind, message, send_mail=False
        )

    add(
        "welcome",
        "Welcome",
        "Welcome to SpendWise! Alerts about your budget, spending and "
        "savings goals will appear here. You can choose which alerts "
        "you want in Profile & Settings."
    )

    # Budget for the current month
    if prefs["notify_budget"]:
        check_budget_alert(user_id, receiver_email, this_month)

    transactions = database.get_transactions(user_id)

    if not transactions:
        return len(database.get_notifications(user_id)) - before

    expense_rows = [t for t in transactions if t[2] == "Expense"]

    exp_by_month = {}
    inc_by_month = {}

    for t in transactions:
        month = str(t[6])[:7]
        bucket = exp_by_month if t[2] == "Expense" else inc_by_month
        bucket[month] = bucket.get(month, 0.0) + float(t[3])

    # ---------------- spending insights ----------------
    if prefs["notify_insights"] and exp_by_month:

        months = sorted(exp_by_month)
        latest = months[-1]

        # biggest category of the latest month
        categories = database.get_monthly_category_expenses(user_id, latest)

        if categories:
            cat, amt = categories[0]
            share = float(amt) / exp_by_month[latest] * 100

            add(
                f"insight_topcat_{latest}",
                "Spending Insight",
                f"In {latest}, your biggest expense category was {cat}: "
                f"{_money(amt)} ({share:.0f}% of that month's spending)."
            )

        # latest month compared with the month before
        if len(months) >= 2:
            prev = months[-2]
            now_total = exp_by_month[latest]
            prev_total = exp_by_month[prev]

            if prev_total > 0:
                change = (now_total - prev_total) / prev_total * 100

                if change >= 10:
                    add(
                        f"insight_trend_{latest}",
                        "Spending Increase",
                        f"Your spending in {latest} was {_money(now_total)}, "
                        f"up {change:.0f}% from {prev} "
                        f"({_money(prev_total)})."
                    )

                elif change <= -10:
                    add(
                        f"insight_trend_{latest}",
                        "Spending Decrease",
                        f"Good job! Your spending in {latest} was "
                        f"{_money(now_total)}, down {abs(change):.0f}% from "
                        f"{prev} ({_money(prev_total)})."
                    )

        # weekly summary (last 7 days), once per week
        since = str(today - timedelta(days=6))
        week = [t for t in expense_rows if str(t[6])[:10] >= since]

        if week:
            total = sum(float(t[3]) for t in week)
            per_cat = {}

            for t in week:
                per_cat[t[4]] = per_cat.get(t[4], 0.0) + float(t[3])

            top = max(per_cat, key=per_cat.get)
            iso = today.isocalendar()

            add(
                f"weekly_{iso[0]}_{iso[1]}",
                "Weekly Summary",
                f"In the last 7 days you spent {_money(total)} on "
                f"{len(week)} expense(s). Most of it went to {top} "
                f"({_money(per_cat[top])})."
            )

    # ---------------- savings target (past months only) ----------------
    if prefs["notify_insights"]:

        past = [m for m in sorted(inc_by_month) if m < this_month]

        if past:
            m = past[-1]
            income_m = inc_by_month[m]
            spent_m = exp_by_month.get(m, 0.0)

            if income_m > 0:
                rate = (income_m - spent_m) / income_m * 100
                target = prefs["savings_target_pct"]

                if rate >= target:
                    add(
                        f"savings_rate_{m}",
                        "Savings Target Met",
                        f"In {m} you saved {rate:.0f}% of your income. "
                        f"Your target is {target:.0f}%. Well done!"
                    )
                else:
                    add(
                        f"savings_rate_{m}",
                        "Savings Target Missed",
                        f"In {m} you saved {rate:.0f}% of your income, "
                        f"below your {target:.0f}% target."
                    )

    # ---------------- unusual expenses ----------------
    if prefs["notify_unusual"]:

        limit, unusual = ai_engin.detect_unusual_transactions(transactions)

        if limit is not None and unusual:

            recent_from = str(today - timedelta(days=30))

            picks = [t for t in unusual if str(t[6])[:10] >= recent_from]
            picks += unusual[:3]

            seen = set()

            for t in picks:
                if t[0] in seen or len(seen) >= 5:
                    continue

                seen.add(t[0])

                add(
                    f"unusual_{t[0]}",
                    "Unusual Expense",
                    f"Unusual expense: {_money(t[3])} on {t[4]} "
                    f"({str(t[6])[:10]}"
                    + (f", {t[5]}" if t[5] else "")
                    + f"). It is {float(t[3]) / limit:.1f}x above your "
                    "normal spending limit."
                )

    # ---------------- reminder ----------------
    if prefs["notify_reminders"]:

        last_text = max(str(t[6])[:10] for t in transactions)

        try:
            days = (today - date.fromisoformat(last_text)).days
        except ValueError:
            days = 0

        if days >= prefs["inactivity_days"]:
            add(
                f"inactive_{last_text}",
                "Reminder",
                f"You have not added any transaction for {days} days "
                f"(last one: {last_text}). Keep your tracking up to date!"
            )

    # ---------------- savings goals ----------------
    if prefs["notify_goals"]:

        for gid, gname, target, saved, _created in \
                database.get_savings_goals(user_id):

            if not target or float(target) <= 0:
                continue

            pct = float(saved) / float(target) * 100

            if pct >= 100:
                check_savings_goal_alert(
                    user_id, receiver_email, gid, gname, target, saved
                )

            elif pct >= 50:
                milestone = 75 if pct >= 75 else 50

                add(
                    f"goal_{gid}_{milestone}",
                    "Goal Progress",
                    f"Your savings goal '{gname}' is {pct:.0f}% complete "
                    f"({_money(saved)} of {_money(target)}). "
                    "Keep going!"
                )

    return len(database.get_notifications(user_id)) - before