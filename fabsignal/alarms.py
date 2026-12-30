"""Per-signal SPC rules and local incident ledger. No failure labels are used."""
from contextlib import closing
import json
import math
import sqlite3
import time

import pandas as pd

WARMUP = 30
PRACTICE = {"Temperature": [400., 2.]}
PATTERNS = {
    "Upper": [407., 401., 408.],
    "Lower": [393., 399., 392.],
    "Alternating": [407., 400., 392.],
}


def estimate(frame):
    """Freeze provisional individuals-chart limits from the initial batch only."""
    changes = frame.diff().abs()
    sigma = changes.mean() / 1.128
    eligible = (frame.count() >= 20) & (changes.count() >= 15) & (sigma > 0)
    return {k: [float(frame[k].mean()), float(sigma[k])] for k in frame.columns[eligible]}


def transition(old, value, center, sigma):
    """Advance one channel one source position. A gap cannot establish normality."""
    phase = old.get("phase", "Normal")
    streak = old.get("streak", 0)
    pattern = old.get("pattern")
    pending = old.get("pending", [])
    if value is None or not math.isfinite(value):
        return dict(phase=phase, streak=0, pattern=pattern, pending=[], side=None)
    side = 1 if value > center + 3*sigma else -1 if value < center - 3*sigma else 0
    if side:
        streak = 0
        previous = next((v for v in reversed(pending) if v), 0)
        if previous:
            pattern = "Alternating" if previous != side else ("Upper" if side > 0 else "Lower")
            phase = "Critical"
        elif phase != "Critical":
            phase = "Warning"
    else:
        streak = min(streak+1, 3)
        if phase in ("Critical", "Warning") and streak == 3:
            phase = "Recovered" if pattern else "Normal"
    return dict(phase=phase, streak=streak, pattern=pattern,
                pending=(pending+[side])[-2:], side=side)


def setup(db):
    # Use separate execute calls so callers can include setup in a transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS alarm_state(
        id INTEGER PRIMARY KEY, cursor INTEGER, limits TEXT, channels TEXT)""")
    db.execute("INSERT OR IGNORE INTO alarm_state VALUES (1,0,'{}','{}')")
    db.execute("""CREATE TABLE IF NOT EXISTS incidents(
        id INTEGER PRIMARY KEY, signal TEXT, opened INTEGER, pattern TEXT,
        phase TEXT, acknowledged TEXT, closed REAL, version INTEGER DEFAULT 1)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS open_per_signal
                  ON incidents(signal) WHERE closed IS NULL""")
    db.execute("""CREATE TABLE IF NOT EXISTS journal(
        id INTEGER PRIMARY KEY, incident INTEGER, signal TEXT, seq INTEGER,
        at REAL, action TEXT, actor TEXT, note TEXT)""")


def log(db, incident, signal, seq, at, action, actor="Monitor", note=""):
    db.execute("""INSERT INTO journal(incident,signal,seq,at,action,actor,note)
                  VALUES (?,?,?,?,?,?,?)""", (incident,signal,seq,at,action,actor,note))


def apply(db, signal, old, state, seq, picked):
    """Track an open case independently of the statistical condition."""
    phase = state["phase"]
    prior = old.get("phase","Normal")
    change = phase != prior or state["pattern"] != old.get("pattern")
    case = old.get("case")
    if change:
        if phase == "Critical" and not case:
            case = db.execute("""INSERT INTO incidents(signal,opened,pattern,phase)
                                 VALUES (?,?,?,?)""",(signal,seq,state["pattern"],phase)).lastrowid
        elif case:
            # A new breach after recovery invalidates the prior sign-off.
            db.execute("""UPDATE incidents SET phase=?, pattern=?, version=version+1,
                       acknowledged=CASE WHEN ? THEN NULL ELSE acknowledged END WHERE id=?""",
                       (phase,state["pattern"],prior=="Recovered",case))
        note = state["pattern"] if phase=="Critical" else ""
        log(db,case,signal,seq,picked,phase,note=note)
    if case:
        state["case"] = case


def advance(db, fixed=None):
    """Process each arrival exactly once within the caller's ingestion transaction."""
    cursor, saved, states = db.execute("SELECT cursor,limits,channels FROM alarm_state").fetchone()
    if not cursor and fixed is None:
        rows = db.execute("SELECT measurements FROM received ORDER BY seq LIMIT ?",
                          (WARMUP,)).fetchall()
        if len(rows)<WARMUP:
            return
        limits = estimate(pd.DataFrame([json.loads(row[0]) for row in rows], dtype=float))
        cursor = WARMUP
    else:
        limits = fixed if fixed is not None else json.loads(saved)
    channels = json.loads(states)
    for seq, picked, payload in db.execute(
            "SELECT seq,picked,measurements FROM received WHERE seq>? ORDER BY seq",(cursor,)):
        values = json.loads(payload)
        for signal,(mean,sigma) in limits.items():
            old = channels.get(signal,{})
            state = transition(old,values.get(signal),mean,sigma)
            apply(db,signal,old,state,seq,picked)
            channels[signal]=state
        cursor=seq
    db.execute("UPDATE alarm_state SET cursor=?,limits=?,channels=?",
               (cursor,json.dumps(limits),json.dumps(channels)))


def act(path, case, version, action, engineer, note=""):
    """Serialize human actions against polls and reject a stale form."""
    engineer, note = engineer.strip(), note.strip()
    if not engineer or action not in ("Acknowledge","Add note","Close"):
        raise ValueError("Enter an engineer name and a valid action.")
    if action != "Acknowledge" and not note:
        raise ValueError("Document your findings before saving.")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT signal,phase,acknowledged FROM incidents
                          WHERE id=? AND closed IS NULL AND version=?""",(case,version)).fetchone()
        if not row:
            raise ValueError("Incident changed. Refresh and review its latest state.")
        signal,phase,ack=row
        cursor,encoded=db.execute("SELECT cursor,channels FROM alarm_state").fetchone()
        now=time.time()
        if action=="Acknowledge":
            if ack:
                raise ValueError("Already acknowledged.")
            db.execute("UPDATE incidents SET acknowledged=? WHERE id=?",(engineer,case))
        if action=="Close":
            if phase!="Recovered" or not ack:
                raise ValueError("Closure requires statistical recovery and acknowledgment.")
            db.execute("UPDATE incidents SET phase='Closed',closed=? WHERE id=?",(now,case))
            channels=json.loads(encoded)
            channels[signal]={**channels[signal],"phase":"Normal","pattern":None,"case":None}
            db.execute("UPDATE alarm_state SET channels=?",(json.dumps(channels),))
        db.execute("UPDATE incidents SET version=version+1 WHERE id=?",(case,))
        log(db,case,signal,cursor,now,action,engineer,note)


def practice(path, readings=()):
    """Separate hypothetical chamber with fixed 394–406 °C limits."""
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS received(
            seq INTEGER PRIMARY KEY, record INTEGER, test_time TEXT, picked REAL, measurements TEXT)""")
        setup(db)
        seq=db.execute("SELECT coalesce(max(seq),0) FROM received").fetchone()[0]
        for value in readings:
            seq+=1
            db.execute("INSERT INTO received VALUES (?,?,?,?,?)",
                       (seq,seq,f"Step {seq}",time.time(),json.dumps({"Temperature":value})))
        advance(db,PRACTICE)


def snapshot(path, *, with_history=True):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        cursor,limits,channels=db.execute("SELECT cursor,limits,channels FROM alarm_state").fetchone()
        cases=pd.read_sql_query("""SELECT i.*, r.test_time, r.record, r.picked FROM incidents i
            JOIN received r ON i.opened=r.seq ORDER BY i.id DESC""",db)
        history=pd.read_sql_query("""SELECT j.*,r.test_time,r.record FROM journal j
            JOIN received r ON j.seq=r.seq ORDER BY j.id DESC""",db) if with_history else None
        total=db.execute("SELECT count(*) FROM received").fetchone()[0]
    return total,cursor,json.loads(limits),json.loads(channels),cases,history


def readings(path, signal, start, end):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        return pd.read_sql_query("""SELECT seq,record,test_time,picked,
            json_extract(measurements,?) AS value FROM received
            WHERE seq BETWEEN ? AND ? ORDER BY seq""",
            db,params=("$."+signal,start,end))
