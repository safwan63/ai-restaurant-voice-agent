# Database Schema Documentation

Persistence is handled with Python's built-in `sqlite3` module in [`database.py`](../database.py).

- **Database Engine:** SQLite 3
- **Database File:** `reservations.db` (relative path defined by `DB_NAME = "reservations.db"`)
- **Initialization:** `create_table()` runs automatically when `database.py` is imported, creating the `reservations` table if it does not already exist.
- **Git Status:** Excluded via `.gitignore` (`*.db`) so local reservation data is never committed.

> **Important:** Because `DB_NAME` is a relative filename, start the FastAPI server from the project root directory so it reads and writes the intended `reservations.db` file.

---

## Tables

### 1. `reservations`

Verified SQL definition from `database.py` and `sqlite_master`:

```sql
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    guests INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    status TEXT NOT NULL
);
```

| Column | SQLite Type | Nullable | Primary Key | Constraints / Format | Description |
| --- | --- | --- | --- | --- | --- |
| `id` | `INTEGER` | Auto | Yes (`AUTOINCREMENT`) | Unique positive integer | Unique reservation request identifier. |
| `name` | `TEXT` | No | No | Stripped non-empty string (validated in `tools.py`) | Customer's name. |
| `guests` | `INTEGER` | No | No | Integer `>= 1` (validated in `tools.py`) | Number of guests. |
| `date` | `TEXT` | No | No | `YYYY-MM-DD`, must not be earlier than today in `Asia/Kolkata` | Requested reservation date. |
| `time` | `TEXT` | No | No | `HH:MM` (24-hour format validated via `strptime`) | Requested reservation time. |
| `status` | `TEXT` | No | No | Set to `"request_received"` on insert | Current lifecycle status of the request. |

### 2. `sqlite_sequence`

Automatically created and managed by SQLite because `reservations.id` uses `AUTOINCREMENT`:

```sql
CREATE TABLE sqlite_sequence(name, seq);
```

### Indexes

No secondary indexes are currently defined on `reservations` (only the implicit primary key on `id`).

---

## Status Values

The only status written by the current implementation is:

| Status Value | Written By | Meaning |
| --- | --- | --- |
| `"request_received"` | `save_reservation()` | Reservation request was validated and saved locally. It does **not** guarantee real restaurant table availability or staff confirmation. |

---

## Data Access Functions (`database.py`)

| Function | Signature | Behavior | Return Value |
| --- | --- | --- | --- |
| `connect_db` | `connect_db()` | Opens a new connection to `reservations.db`. | `sqlite3.Connection` |
| `create_table` | `create_table()` | Ensures `reservations` table exists, commits, and closes connection. Called at module import. | `None` |
| `save_reservation` | `save_reservation(name, guests, date, time)` | Executes parameterized `INSERT` with status `"request_received"`, commits, closes connection. | `int` (`cursor.lastrowid`) |
| `get_reservation` | `get_reservation(reservation_id)` | Uses `sqlite3.Row` factory and parameterized `SELECT * FROM reservations WHERE id = ?`, closes connection. | `dict` or `None` |

### SQL Injection Protection

Both `save_reservation()` and `get_reservation()` use parameterized `?` placeholders rather than string interpolation, preventing SQL injection attacks.

---

## Current Schema Limitations

1. **No duplicate prevention constraint:** There is no `UNIQUE` constraint on `(name, guests, date, time)` and no application-level duplicate lookup before inserting.
2. **No timestamps:** There are no `created_at` or `updated_at` columns.
3. **No contact info:** Customer phone number or email is not stored, which would be needed for real receptionist follow-up or handoff.
4. **No table inventory / capacity schema:** There is no `tables` or `availability` table to check real seat capacity or overlapping time slots.
5. **No modification/cancellation support:** There are no update or soft-delete (`cancelled`) functions or tool definitions.
6. **No secondary indexes:** Queries by `date` or `name` (if added later) would scan the table without an index.
7. **Single-file local storage:** SQLite suits prototypes and single-instance deployments; multi-worker production systems should consider PostgreSQL or MySQL.
