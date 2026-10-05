import sqlite3


DB_NAME = "expense_analyzer.db"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_connection():
    return sqlite3.connect(DB_NAME)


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

    connection.commit()
    connection.close()


# =========================================================
# CREATE USER
# =========================================================

def add_user(name, email, password):

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            INSERT INTO users
            (name, email, password)
            VALUES (?, ?, ?)
            """,
            (
                name.strip(),
                email.strip().lower(),
                password
            )
        )

        connection.commit()

        return True

    except sqlite3.IntegrityError:

        return False

    finally:

        connection.close()


# =========================================================
# LOGIN
# =========================================================

def login_user(email, password):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id, name, email, password
        FROM users
        WHERE LOWER(email) = LOWER(?)
        AND password = ?
        """,
        (
            email.strip(),
            password
        )
    )

    user = cursor.fetchone()

    connection.close()

    return user


# =========================================================
# RESET PASSWORD
# =========================================================

def reset_password(email, new_password):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        UPDATE users
        SET password = ?
        WHERE LOWER(email) = LOWER(?)
        """,
        (
            new_password,
            email.strip()
        )
    )

    connection.commit()

    result = cursor.rowcount > 0

    connection.close()

    return result


# =========================================================
# ADD TRANSACTION
# =========================================================

def add_transaction(
    user_id,
    transaction_type,
    amount,
    category,
    description,
    transaction_date
):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO transactions
        (
            user_id,
            transaction_type,
            amount,
            category,
            description,
            date
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            transaction_type,
            amount,
            category,
            description,
            str(transaction_date)
        )
    )

    connection.commit()
    connection.close()


# =========================================================
# GET TRANSACTIONS
# =========================================================

def get_transactions(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            id,
            user_id,
            transaction_type,
            amount,
            category,
            description,
            date
        FROM transactions
        WHERE user_id = ?
        ORDER BY date DESC, id DESC
        """,
        (user_id,)
    )

    rows = cursor.fetchall()

    connection.close()

    return rows


# =========================================================
# TOTAL INCOME
# =========================================================

def get_total_income(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Income'
        """,
        (user_id,)
    )

    total = cursor.fetchone()[0]

    connection.close()

    return float(total or 0)


# =========================================================
# TOTAL EXPENSE
# =========================================================

def get_total_expense(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        """,
        (user_id,)
    )

    total = cursor.fetchone()[0]

    connection.close()

    return float(total or 0)


# =========================================================
# EXPENSE BY CATEGORY
# =========================================================

def get_expense_by_category(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT category, SUM(amount)
        FROM transactions
        WHERE user_id = ?
        AND transaction_type = 'Expense'
        GROUP BY category
        ORDER BY SUM(amount) DESC
        """,
        (user_id,)
    )

    rows = cursor.fetchall()

    connection.close()

    return rows


# =========================================================
# DELETE ONE TRANSACTION
# =========================================================

def delete_transaction(transaction_id, user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        DELETE FROM transactions
        WHERE id = ?
        AND user_id = ?
        """,
        (
            transaction_id,
            user_id
        )
    )

    deleted = cursor.rowcount

    connection.commit()
    connection.close()

    return deleted


# =========================================================
# DELETE ALL TRANSACTIONS
# =========================================================

def delete_all_transactions(user_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        DELETE FROM transactions
        WHERE user_id = ?
        """,
        (user_id,)
    )

    deleted = cursor.rowcount

    connection.commit()
    connection.close()

    return deleted


# =========================================================
# INITIALIZE DATABASE
# =========================================================

create_database()