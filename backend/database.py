import json
import sqlite3
from contextlib import closing
from contextvars import ContextVar
from datetime import UTC, datetime

import pandas as pd

from . import config
from .train import reference_data

study_file = ContextVar("study_file", default=None)


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def study_connection():
    return closing(connect(study_file.get() or config.DATABASE))


def initialize_studies(path):
    with closing(connect(path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS studies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT NOT NULL,
                created_at TEXT NOT NULL,
                entries TEXT NOT NULL
            )
        """)


def initialize():
    config.DATABASE.parent.mkdir(parents=True, exist_ok=True)
    reference = reference_data()
    initialize_studies(config.DATABASE)
    with closing(connect(config.DATABASE)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS districts (
                id INTEGER PRIMARY KEY,
                income INTEGER NOT NULL,
                age INTEGER NOT NULL,
                rooms REAL NOT NULL,
                bedrooms REAL NOT NULL,
                population INTEGER NOT NULL,
                occupancy REAL NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                observed INTEGER NOT NULL,
                fold INTEGER NOT NULL,
                expected INTEGER NOT NULL
            )
        """)
        with db:
            db.executemany(
                """
                INSERT OR REPLACE INTO districts
                (id, income, age, rooms, bedrooms, population, occupancy,
                 latitude, longitude, observed, fold, expected)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                reference.itertuples(name=None),
            )
        return pd.read_sql_query(
            "SELECT * FROM districts ORDER BY id", db, index_col="id"
        )


def save_study(title, notes, entries):
    date = datetime.now(UTC).isoformat()
    with study_connection() as db, db:
        cursor = db.execute(
            "INSERT INTO studies (title, notes, created_at, entries) VALUES (?, ?, ?, ?)",
            (title, notes, date, json.dumps(entries, ensure_ascii=False)),
        )
        return cursor.lastrowid


def list_studies():
    with study_connection() as db:
        rows = db.execute("""
            SELECT id, title, notes, created_at, json_array_length(entries) AS size
            FROM studies ORDER BY id DESC
        """)
        return [dict(row) for row in rows]


def get_study(number):
    with study_connection() as db:
        row = db.execute("SELECT * FROM studies WHERE id = ?", (number,)).fetchone()
        if row is None:
            return None
        return {**row, "entries": json.loads(row["entries"])}


def edit_study(number, title, notes):
    with study_connection() as db, db:
        db.execute(
            "UPDATE studies SET title = ?, notes = ? WHERE id = ?",
            (title, notes, number),
        )


def delete_study(number):
    with study_connection() as db, db:
        db.execute("DELETE FROM studies WHERE id = ?", (number,))
