import sqlite3
from datetime import date

DB_NAME = "expense_analyzer.db"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_connection():
    connection = sqlite3.connect(DB_NAME)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# =========================================================
# CREATE DATABASE
# =========================================================

def create_database():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            month TEXT NOT NULL,
            amount REAL NOT NULL,
            UNIQUE(user_id, month),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS savings_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            goal_name TEXT NOT NULL,
            target_amount REAL NOT NULL,
            saved_amount REAL DEFAULT 0,
            created_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS savings_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            entry_date TEXT NOT NULL,
            description TEXT,
            FOREIGN KEY (goal_id) REFERENCES savings_goals(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Notification history prevents repeated alerts.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notification_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            alert_key TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            message TEXT NOT NULL,
            channel TEXT DEFAULT 'Website',
            created_at TEXT NOT NULL,
            UNIQUE(user_id, alert_key),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Migrate old saved amounts into savings history.
    cursor.execute("""
        INSERT INTO savings_entries (
            goal_id, user_id, amount, entry_date, description
        )
        SELECT
            g.id,
            g.user_id,
            g.saved_amount,
            g.created_date,
            'Previous saved amount'
        FROM savings_goals g
        WHERE g.saved_amount > 0
        AND NOT EXISTS (
            SELECT 1
            FROM savings_entries e
            WHERE e.goal_id = g.id
        )
    """)

    # Per-user settings (e.g. high expense alert limit).
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            PRIMARY KEY (user_id, key),
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_transactions_user_date
        ON transactions(user_id, date)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_savings_entries_goal
        ON savings_entries(goal_id, user_id)
    """)

    connection.commit()
    connection.close()


# =========================================================
# USER FUNCTIONS
# =========================================================

def add_user(name, email, password):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO users (name, email, password)
            VALUES (?, ?, ?)
        """, (name.strip(), email.strip().lower(), password))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def login_user(email, password):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, email, password
        FROM users
        WHERE LOWER(email) = LOWER(?)
        AND password = ?
    """, (email.strip(), password))

    user = cursor.fetchone()
    connection.close()

    return user


def reset_password(email, new_password):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE users
        SET password = ?
        WHERE LOWER(email) = LOWER(?)
    """, (new_password, email.strip().lower()))

    connection.commit()
    result = cursor.rowcount > 0
    connection.close()

    return result


def change_password(user_id, old_password, new_password):
    """Change password only if the old password is correct."""

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE users
        SET password = ?
        WHERE id = ? AND password = ?
    """, (new_password, user_id, old_password))

    connection.commit()
    result = cursor.rowcount > 0
    connection.close()

    return result


def get_user_setting(user_id, key, default=None):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT value
        FROM user_settings
        WHERE user_id = ? AND key = ?
    """, (user_id, key))

    row = cursor.fetchone()
    connection.close()

    return row[0] if row else default


def set_user_setting(user_id, key, value):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO user_settings (user_id, key, value)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, key)
        DO UPDATE SET value = excluded.value
    """, (user_id, key, str(value)))

    connection.commit()
    connection.close()

    return True


def get_all_user_settings(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT key, value
        FROM user_settings
        WHERE user_id = ?
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return {key: value for key, value in rows}


def delete_user(user_id):
    """Permanently delete the account and ALL of its data."""

    connection = get_connection()
    cursor = connection.cursor()

    for table in (
        "notification_history",
        "savings_entries",
        "savings_goals",
        "budgets",
        "transactions",
        "user_settings",
        "dataset_import_log"
    ):
        try:
            cursor.execute(
                f"DELETE FROM {table} WHERE user_id = ?",
                (user_id,)
            )
        except sqlite3.OperationalError:
            pass  # table does not exist yet

    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))

    deleted = cursor.rowcount > 0

    connection.commit()
    connection.close()

    return deleted


def update_user_profile(user_id, name, email):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE users
            SET name = ?, email = ?
            WHERE id = ?
        """, (name.strip(), email.strip().lower(), user_id))

        connection.commit()
        result = cursor.rowcount > 0

    except sqlite3.IntegrityError:
        result = False

    finally:
        connection.close()

    return result


def get_user_by_id(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, email
        FROM users
        WHERE id = ?
    """, (user_id,))

    user = cursor.fetchone()
    connection.close()

    return user


# =========================================================
# TRANSACTION FUNCTIONS
# =========================================================

def add_transaction(
    user_id,
    transaction_type,
    amount,
    category,
    description,
    transaction_date
):

    if float(amount) <= 0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO transactions (
            user_id, transaction_type, amount,
            category, description, date
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        transaction_type,
        float(amount),
        category,
        description,
        str(transaction_date)
    ))

    connection.commit()
    connection.close()

    return True


def get_transactions(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, user_id, transaction_type,
               amount, category, description, date
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC, id DESC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


def update_transaction(
    transaction_id,
    user_id,
    transaction_type,
    amount,
    category,
    description,
    transaction_date
):

    if float(amount) <= 0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE transactions
        SET transaction_type = ?,
            amount = ?,
            category = ?,
            description = ?,
            date = ?
        WHERE id = ? AND user_id = ?
    """, (
        transaction_type,
        float(amount),
        category,
        description,
        str(transaction_date),
        transaction_id,
        user_id
    ))

    updated = cursor.rowcount > 0
    connection.commit()
    connection.close()

    return updated


def delete_transaction(transaction_id, user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM transactions
        WHERE id = ? AND user_id = ?
    """, (transaction_id, user_id))

    deleted = cursor.rowcount
    connection.commit()
    connection.close()

    return deleted


def delete_all_transactions(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM transactions
        WHERE user_id = ?
    """, (user_id,))

    deleted = cursor.rowcount
    connection.commit()
    connection.close()

    return deleted


# =========================================================
# INCOME AND EXPENSE TOTALS
# =========================================================

def get_total_income(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Income'
    """, (user_id,))

    total = cursor.fetchone()[0]
    connection.close()

    return float(total or 0)


def get_total_expense(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
    """, (user_id,))

    total = cursor.fetchone()[0]
    connection.close()

    return float(total or 0)


def get_expense_by_category(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT category, SUM(amount)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        GROUP BY category
        ORDER BY SUM(amount) DESC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


def get_all_transactions(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT amount, category, date
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        ORDER BY date DESC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


# =========================================================
# MONTHLY ANALYSIS
# =========================================================

def get_monthly_expenses(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT substr(date, 1, 7), SUM(amount)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        GROUP BY substr(date, 1, 7)
        ORDER BY substr(date, 1, 7) ASC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


def get_monthly_category_expenses(user_id, month):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT category, SUM(amount)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        AND substr(date, 1, 7) = ?
        GROUP BY category
        ORDER BY SUM(amount) DESC
    """, (user_id, month))

    rows = cursor.fetchall()
    connection.close()

    return rows


# =========================================================
# MONTHLY BUDGET
# =========================================================

def set_monthly_budget(user_id, month, amount):

    if float(amount) <= 0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO budgets (user_id, month, amount)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, month)
        DO UPDATE SET amount = excluded.amount
    """, (user_id, month, float(amount)))

    connection.commit()
    connection.close()

    return True


def get_monthly_budget(user_id, month):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT amount
        FROM budgets
        WHERE user_id = ? AND month = ?
    """, (user_id, month))

    result = cursor.fetchone()
    connection.close()

    return float(result[0]) if result else 0.0


def get_monthly_total_expense(user_id, month):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        AND substr(date, 1, 7) = ?
    """, (user_id, month))

    total = cursor.fetchone()[0]
    connection.close()

    return float(total or 0)


# =========================================================
# SAVINGS GOALS
# =========================================================

def add_savings_goal(user_id, goal_name, target_amount):

    if float(target_amount) <= 0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO savings_goals (
            user_id, goal_name, target_amount,
            saved_amount, created_date
        )
        VALUES (?, ?, ?, 0, ?)
    """, (
        user_id,
        goal_name.strip(),
        float(target_amount),
        str(date.today())
    ))

    connection.commit()
    connection.close()

    return True


def get_savings_goals(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, goal_name, target_amount,
               saved_amount, created_date
        FROM savings_goals
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


def add_savings_entry(
    goal_id,
    user_id,
    amount,
    entry_date,
    description=""
):

    amount = float(amount)

    if amount <= 0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id
        FROM savings_goals
        WHERE id = ? AND user_id = ?
    """, (goal_id, user_id))

    if not cursor.fetchone():
        connection.close()
        return False

    cursor.execute("""
        INSERT INTO savings_entries (
            goal_id, user_id, amount,
            entry_date, description
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        goal_id,
        user_id,
        amount,
        str(entry_date),
        description
    ))

    cursor.execute("""
        UPDATE savings_goals
        SET saved_amount = (
            SELECT COALESCE(SUM(amount), 0)
            FROM savings_entries
            WHERE goal_id = ? AND user_id = ?
        )
        WHERE id = ? AND user_id = ?
    """, (goal_id, user_id, goal_id, user_id))

    connection.commit()
    connection.close()

    return True


def get_savings_entries(goal_id, user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, goal_id, user_id,
               amount, entry_date, description
        FROM savings_entries
        WHERE goal_id = ? AND user_id = ?
        ORDER BY entry_date DESC, id DESC
    """, (goal_id, user_id))

    entries = cursor.fetchall()
    connection.close()

    return entries


def delete_savings_entry(entry_id, goal_id, user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM savings_entries
        WHERE id = ? AND goal_id = ? AND user_id = ?
    """, (entry_id, goal_id, user_id))

    deleted = cursor.rowcount

    if deleted > 0:
        cursor.execute("""
            UPDATE savings_goals
            SET saved_amount = (
                SELECT COALESCE(SUM(amount), 0)
                FROM savings_entries
                WHERE goal_id = ? AND user_id = ?
            )
            WHERE id = ? AND user_id = ?
        """, (goal_id, user_id, goal_id, user_id))

    connection.commit()
    connection.close()

    return deleted


def update_savings_amount(goal_id, user_id, saved_amount):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        UPDATE savings_goals
        SET saved_amount = ?
        WHERE id = ? AND user_id = ?
    """, (float(saved_amount), goal_id, user_id))

    updated = cursor.rowcount
    connection.commit()
    connection.close()

    return updated


def delete_savings_goal(goal_id, user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM savings_entries
        WHERE goal_id = ? AND user_id = ?
    """, (goal_id, user_id))

    cursor.execute("""
        DELETE FROM savings_goals
        WHERE id = ? AND user_id = ?
    """, (goal_id, user_id))

    deleted = cursor.rowcount
    connection.commit()
    connection.close()

    return deleted


# =========================================================
# NOTIFICATION HISTORY
# =========================================================

def notification_exists(user_id, alert_key):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id
        FROM notification_history
        WHERE user_id = ? AND alert_key = ?
    """, (user_id, alert_key))

    result = cursor.fetchone()
    connection.close()

    return result is not None


def add_notification(
    user_id,
    alert_key,
    alert_type,
    message,
    channel="Website"
):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO notification_history (
                user_id, alert_key, alert_type,
                message, channel, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            alert_key,
            alert_type,
            message,
            channel,
            str(date.today())
        ))

        connection.commit()
        result = True

    except sqlite3.IntegrityError:
        result = False

    finally:
        connection.close()

    return result


def get_notifications(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, alert_type, message, channel, created_at
        FROM notification_history
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,))

    rows = cursor.fetchall()
    connection.close()

    return rows


def delete_notifications(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM notification_history
        WHERE user_id = ?
    """, (user_id,))

    deleted = cursor.rowcount
    connection.commit()
    connection.close()

    return deleted


# =========================================================
# INITIALIZE DATABASE
# =========================================================

create_database()

# =========================================================
# KAGGLE DATASET IMPORT
# =========================================================

def import_kaggle_transactions(user_id, conversion_rate=30.8427):

    import csv
    import os

    base_folder = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(base_folder, "data", "transactions.csv")

    if not os.path.exists(csv_path):
        return {
            "success": False,
            "message": "transactions.csv file not found!"
        }

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dataset_import_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                source_id TEXT NOT NULL,
                UNIQUE(user_id, source_id)
            )
        """)

        imported_count = 0
        skipped_count = 0

        with open(csv_path, "r", encoding="utf-8-sig", newline="") as file:

            reader = csv.DictReader(file)

            # Normalize CSV column names
            if not reader.fieldnames:
                return {
                    "success": False,
                    "message": "CSV file is empty!"
                }

            reader.fieldnames = [
                name.strip().replace("\ufeff", "")
                for name in reader.fieldnames
            ]

            required_columns = [
                "Transaction ID",
                "Date",
                "Description",
                "Category",
                "Subcategory",
                "Amount (TND)",
                "Type"
            ]

            missing_columns = [
                col for col in required_columns
                if col not in reader.fieldnames
            ]

            if missing_columns:
                return {
                    "success": False,
                    "message": "Missing CSV columns: " + ", ".join(missing_columns)
                    + ". Available columns: " + ", ".join(reader.fieldnames)
                }

            for row in reader:

                # Normalize row values
                row = {
                    str(key).strip(): (value or "").strip()
                    for key, value in row.items()
                    if key is not None
                }

                source_id = row.get("Transaction ID", "")

                if not source_id:
                    skipped_count += 1
                    continue

                transaction_type = row.get("Type", "").strip().title()

                if transaction_type not in ["Income", "Expense"]:
                    skipped_count += 1
                    continue

                cursor.execute("""
                    SELECT id FROM dataset_import_log
                    WHERE user_id = ? AND source_id = ?
                """, (user_id, source_id))

                if cursor.fetchone():
                    skipped_count += 1
                    continue

                try:
                    amount = abs(float(
                        row.get("Amount (TND)", "0").replace(",", "")
                    ))
                except ValueError:
                    skipped_count += 1
                    continue

                amount = round(amount * conversion_rate, 2)

                if amount <= 0:
                    skipped_count += 1
                    continue

                category = row.get("Category", "Other")

                if transaction_type == "Income" and row.get("Subcategory"):
                    category = row["Subcategory"]

                cursor.execute("""
                    INSERT INTO transactions (
                        user_id, transaction_type, amount,
                        category, description, date
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    user_id,
                    transaction_type,
                    amount,
                    category or "Other",
                    row.get("Description", ""),
                    row.get("Date", "")
                ))

                cursor.execute("""
                    INSERT INTO dataset_import_log (user_id, source_id)
                    VALUES (?, ?)
                """, (user_id, source_id))

                imported_count += 1

        connection.commit()

        return {
            "success": True,
            "imported": imported_count,
            "skipped": skipped_count,
            "message": "Kaggle Dataset imported successfully!"
        }

    except Exception as error:
        connection.rollback()
        return {
            "success": False,
            "message": str(error)
        }

    finally:
        connection.close()