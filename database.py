import sqlite3
from pathlib import Path

# Database file path
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "expense.db"


def get_connection():
    """
    Create and return a database connection.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    """
    Create all required tables if they don't already exist.
    """

    conn = get_connection()
    cursor = conn.cursor()

    # ---------------- USER TABLE ---------------- #

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            username TEXT NOT NULL,

            email TEXT UNIQUE NOT NULL,

            password TEXT NOT NULL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
    """)

    # ---------------- EXPENSE TABLE ---------------- #

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER,

            expense_date TEXT,

            category TEXT,

            amount REAL,

            payment_mode TEXT,

            description TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(user_id)
            REFERENCES users(id)

        )
    """)
    # ---------------- BUDGET TABLE ---------------- #

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER,

            month INTEGER,

            year INTEGER,

            budget REAL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(user_id)
            REFERENCES users(id)

        )
    """)    

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
    print("Database Created Successfully")