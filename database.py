
import sqlite3

DB_NAME = "reservations.db"


def connect_db():
    return sqlite3.connect(DB_NAME)


def create_table():
    conn = connect_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            guests INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


def save_reservation(name, guests, date, time):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO reservations
        (name, guests, date, time, status)
        VALUES (?, ?, ?, ?, ?)
    """, (name, guests, date, time, "request_received"))

    reservation_id = cursor.lastrowid

    conn.commit()
    conn.close()

    return reservation_id


def get_reservation(reservation_id):

    conn = connect_db()
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM reservations WHERE id = ?",
        (reservation_id,)
    )

    result = cursor.fetchone()

    conn.close()

    return dict(result) if result else None


create_table()
