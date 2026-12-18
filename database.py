import os
import sqlite3

# --------------------------------
# DATABASE CONFIGURATION
# --------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")

# Local development:
#   Uses instance/helpcircle.db by default.
#
# Render production:
#   Set DATABASE_PATH=/var/data/helpcircle.db
#
# The environment variable lets the database live on Render's
# persistent disk instead of the temporary application filesystem.
DEFAULT_DATABASE = os.path.join(INSTANCE_DIR, "helpcircle.db")
DATABASE = os.environ.get("DATABASE_PATH", DEFAULT_DATABASE)

# Ensure the directory containing the database exists.
DATABASE_DIR = os.path.dirname(os.path.abspath(DATABASE))
os.makedirs(DATABASE_DIR, exist_ok=True)

# SQLite connection settings.
DATABASE_TIMEOUT = 30


# --------------------------------
# DATABASE CONNECTION
# --------------------------------

def get_db():
    """
    Open and return a SQLite connection.

    Each connection enables foreign-key checks and waits for up to
    DATABASE_TIMEOUT seconds if another request is writing to the DB.
    """
    con = sqlite3.connect(DATABASE, timeout=DATABASE_TIMEOUT)
    con.row_factory = sqlite3.Row

    # Enforce foreign-key relationships.
    con.execute("PRAGMA foreign_keys = ON")

    # Give SQLite time to recover from brief write locks.
    con.execute("PRAGMA busy_timeout = 30000")

    return con


# --------------------------------
# CREATE DATABASE TABLES
# --------------------------------

def init_db():
    """Create HelpCircle tables and indexes if they do not already exist."""
    con = get_db()

    try:
        # WAL improves read/write behaviour for a small web application.
        # It is configured once during initialization.
        con.execute("PRAGMA journal_mode = WAL")

        cur = con.cursor()

        # 1. USERS TABLE
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                phone TEXT NOT NULL,
                locality TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('volunteer', 'provider', 'admin')),
                organization TEXT,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. OPPORTUNITIES TABLE
        cur.execute("""
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                location TEXT NOT NULL,
                city TEXT DEFAULT 'Pune',
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                working_hours TEXT NOT NULL,
                volunteers_required INTEGER NOT NULL,
                payment_type TEXT NOT NULL,
                payment_amount REAL,
                payment_basis TEXT,
                requirements TEXT,
                status TEXT DEFAULT 'Pending'
                    CHECK(status IN (
                        'Pending',
                        'Approved',
                        'Rejected',
                        'Completed',
                        'Cancelled'
                    )),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(provider_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        # 3. OPPORTUNITY BENEFITS TABLE
        cur.execute("""
            CREATE TABLE IF NOT EXISTS opportunity_benefits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                opportunity_id INTEGER NOT NULL,
                benefit_type TEXT NOT NULL,
                details TEXT,
                FOREIGN KEY(opportunity_id)
                    REFERENCES opportunities(id)
                    ON DELETE CASCADE
            )
        """)

        # 4. APPLICATIONS TABLE
        cur.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                opportunity_id INTEGER NOT NULL,
                volunteer_id INTEGER NOT NULL,
                status TEXT DEFAULT 'Pending'
                    CHECK(status IN (
                        'Pending',
                        'Accepted',
                        'Rejected',
                        'Withdrawn'
                    )),
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(opportunity_id, volunteer_id),
                FOREIGN KEY(opportunity_id)
                    REFERENCES opportunities(id)
                    ON DELETE CASCADE,
                FOREIGN KEY(volunteer_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        # DATABASE INDEXES
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_opportunity_status
            ON opportunities(status)
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_application_volunteer
            ON applications(volunteer_id)
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_application_opportunity
            ON applications(opportunity_id)
        """)

        con.commit()
        print(f"HelpCircle database initialized successfully: {DATABASE}")

    except Exception:
        con.rollback()
        raise

    finally:
        con.close()


# --------------------------------
# RUN DATABASE INITIALIZATION
# --------------------------------

if __name__ == "__main__":
    init_db()
