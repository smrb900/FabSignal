"""Local, append-only wafer results for frozen DOE run sheets."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path
import sqlite3

import pandas as pd

DB = Path(__file__).resolve().parents[1] / "data" / "doe.sqlite"
FIELDS = ("Actual deposition (°C)", "Thickness (nm)", "Resistivity (µΩ·cm)",
          "Sheet resistance (Ω/□)", "Grain size (nm)", "Residual stress (MPa)")
TEMPERATURE, *POSITIVE, STRESS = FIELDS


@contextmanager
def connection():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS studies(
                id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(
                study INTEGER REFERENCES studies(id), wafer TEXT, schedule TEXT NOT NULL,
                PRIMARY KEY(study, wafer));
            CREATE TABLE IF NOT EXISTS readings(
                study INTEGER, wafer TEXT, revision INTEGER, saved TEXT NOT NULL,
                measurements TEXT NOT NULL, notes TEXT NOT NULL,
                PRIMARY KEY(study, wafer, revision),
                FOREIGN KEY(study, wafer) REFERENCES runs(study, wafer));
        """)
        yield db


def studies():
    if not DB.exists():
        return {}
    with connection() as db:
        return dict(db.execute("SELECT id,name FROM studies ORDER BY id DESC"))


def create_study(name, plan):
    name = name.strip()
    if not name or len(name) > 80:
        raise ValueError("Enter a study name of 1–80 characters.")
    with connection() as db:
        try:
            study = db.execute("INSERT INTO studies(name) VALUES (?)", (name,)).lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError("Name already used. Open Wafer results or choose another name.") from exc
        rows = json.loads(plan.runs.to_json(orient="records", double_precision=15))
        db.executemany("INSERT INTO runs VALUES(?,?,?)",
                       [(study, row["Wafer"], json.dumps(row)) for row in rows])
        return study


def save(study, wafer, previous, values, notes):
    if set(values) != set(FIELDS):
        raise ValueError("Submit all fields, leaving unavailable readings blank.")
    if all(v is None for v in values.values()):
        raise ValueError("Enter at least one measurement before saving.")
    for key, value in values.items():
        if value is None:
            continue
        if type(value) not in (int, float) or not isfinite(value):
            raise ValueError(f"Enter a finite number for {key}.")
        if key in POSITIVE and value <= 0:
            raise ValueError(f"{key} must be positive.")
        if key == TEMPERATURE and value < -273.15:
            raise ValueError("Temperature is below absolute zero.")
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM runs WHERE study=? AND wafer=?", (study, wafer)).fetchone():
            raise ValueError("Wafer does not belong to this study.")
        latest = db.execute("SELECT COALESCE(MAX(revision),0) FROM readings WHERE study=? AND wafer=?",
                            (study, wafer)).fetchone()[0]
        if latest != previous:
            raise ValueError("Another session saved this wafer. Reload and review the latest revision.")
        db.execute("INSERT INTO readings VALUES(?,?,?,?,?,?)",
                   (study, wafer, latest + 1, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    json.dumps(values, allow_nan=False), notes.strip()))


def results(study, history=False):
    with connection() as db:
        rows = db.execute("""
            SELECT schedule,revision,saved,measurements,notes FROM runs
            LEFT JOIN readings USING(study,wafer)
            WHERE study=? ORDER BY revision DESC
        """, (study,)).fetchall()
    records = []
    seen = set()
    for schedule, rev, saved, measurements, notes in rows:
        run = json.loads(schedule)
        if run["Wafer"] in seen and not history:
            continue
        seen.add(run["Wafer"])
        values = json.loads(measurements) if rev else dict.fromkeys(FIELDS)
        records.append({**run, "Status": "Recorded" if rev else "Pending", **values,
                        "Notes": notes or "", "Revision": rev or 0, "Saved UTC": saved})
    return sorted(records, key=lambda row: row["Run"])


def export(name, records):
    def safe(text):
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text

    table = pd.DataFrame(records).rename(columns={"Temperature °C": "Setpoint °C"})
    table.insert(0, "Study", safe(name))
    table["Notes"] = table["Notes"].map(safe)
    return table.to_csv(index=False).encode("utf-8-sig")
