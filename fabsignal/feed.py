"""Local SECOM replay source and a separate, read-only incremental consumer."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
from threading import Event, Thread
import time

import pandas as pd

from . import alarms

PERIOD = 60
STALE = 2 * PERIOD
BACKLOG = 5
FIELDS = "seq,record,test_time,failed,available,measurements"


def connect_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True, timeout=3)


class Simulator:
    """Only the simulator writes the source database. One archive pass, no looping."""
    def __init__(self, path, x, meta):
        self.path, self.x, self.meta = path, x, meta
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS events(
                seq INTEGER PRIMARY KEY,record INTEGER UNIQUE,test_time TEXT,
                failed INTEGER,available REAL,measurements TEXT)""")

    def publish(self, count=1, now=None, *, initial=False):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            start=db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
            if initial and start:
                return start
            end=min(len(self.meta),start+count)
            for pos in range(start,end):
                row=self.meta.iloc[pos]
                payload=self.x.iloc[pos].to_json(double_precision=15)
                db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)",
                           (pos+1,int(row.record),str(row.time),int(row.fail),
                            time.time() if now is None else now,payload))
            return end


class Collector:
    def __init__(self, source, local):
        self.source, self.local = source, local
        with closing(sqlite3.connect(local)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS received(
                seq INTEGER PRIMARY KEY,record INTEGER UNIQUE,test_time TEXT,
                failed INTEGER,available REAL,measurements TEXT,picked REAL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS health(
                id INTEGER PRIMARY KEY,last_attempt REAL,last_success REAL,
                new_rows INTEGER,error TEXT)""")
            db.execute("INSERT OR IGNORE INTO health VALUES (1,NULL,NULL,0,NULL)")
            alarms.setup(db)
            alarms.advance(db)

    def poll(self, now=None):
        """Commit cursor, arrivals and last successful check in one local transaction."""
        with closing(sqlite3.connect(self.local)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            cursor=db.execute("SELECT coalesce(max(seq),0) FROM received").fetchone()[0]
            try:
                with closing(connect_readonly(self.source)) as src:
                    batch=src.execute(f"SELECT {FIELDS} FROM events WHERE seq>? ORDER BY seq",
                                      (cursor,)).fetchall()
                    if not batch and src.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0] < cursor:
                        raise ValueError("Source cursor moved backwards")
                for i,row in enumerate(batch,1):
                    if row[0]!=cursor+i or not isinstance(json.loads(row[5]),dict):
                        raise ValueError("Invalid source sequence or payload")
                picked=time.time() if now is None else now
                db.executemany("INSERT INTO received VALUES (?,?,?,?,?,?,?)",
                               [(*row,picked) for row in batch])
                if batch:
                    alarms.advance(db)
                db.execute("UPDATE health SET last_attempt=?,last_success=?,new_rows=?,error=NULL",
                           (picked,picked,len(batch)))
                return len(batch)
            except (sqlite3.Error,ValueError,TypeError) as error:
                db.rollback()
                db.execute("UPDATE health SET last_attempt=?,new_rows=0,error=?",
                           (time.time() if now is None else now,str(error)))
                return 0

    def snapshot(self, total, now=None):
        now=time.time() if now is None else now
        with closing(connect_readonly(self.local)) as db:
            db.execute("BEGIN")
            attempt,success,added,error=db.execute(
                "SELECT last_attempt,last_success,new_rows,error FROM health").fetchone()
            recent=pd.read_sql_query("SELECT * FROM received ORDER BY seq DESC LIMIT 60",db)
        count=int(recent.seq.iloc[0]) if len(recent) else 0
        latest=float(recent.picked.iloc[0]) if count else None
        if error or success is None or now-success>=STALE:
            state="Check failed"
        elif count==total:
            state="Replay complete"
        elif latest is None or now-latest>=STALE:
            state="Stale feed"
        else:
            state="Receiving"
        return dict(state=state,count=count,attempt=attempt,success=success,
                    added=added,error=error,latest=latest),recent


class Replay:
    """One worker per local app process. Simulation and ingestion use different stores."""
    def __init__(self, folder, x, meta):
        folder.mkdir(parents=True, exist_ok=True)
        self.producer=Simulator(folder/"fab.sqlite",x,meta)
        self.reader=Collector(self.producer.path,folder/"monitor.sqlite")
        self.stop=Event()
        self.paused=Event()
        self.total=len(meta)
        self.source_error=None
        self._publish(BACKLOG, initial=True)
        self.reader.poll()
        self.worker=Thread(target=self._run,daemon=True,name="FabSignal replay")
        self.worker.start()

    def _publish(self, amount, *, initial=False):
        try:
            self.producer.publish(amount, initial=initial)
            self.source_error=None
        except sqlite3.Error as error:
            self.source_error=str(error)

    def _run(self):
        deadline=time.monotonic()+PERIOD
        while not self.stop.wait(max(0,deadline-15-time.monotonic())):
            if not self.paused.is_set():
                self._publish(1)
            if self.stop.wait(max(0,deadline-time.monotonic())):
                return
            self.reader.poll()
            deadline+=PERIOD
            if deadline<=time.monotonic():
                deadline=time.monotonic()+PERIOD

    def close(self):
        self.stop.set()
        self.worker.join(timeout=5)
