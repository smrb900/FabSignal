import json
import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from fabsignal.feed import Collector, Simulator, connect_readonly


@pytest.fixture
def feed(tmp_path):
    time = pd.Timestamp("2008-09-02")
    meta = pd.DataFrame({"record":[4,2,1,3], "time":[time]*4,"fail":[0,1,0,0]})
    signals = pd.DataFrame({"S001":[1.,None,3.,4.],"S002":[7.,6.,5.,4.]})
    producer = Simulator(tmp_path/"fab.sqlite",signals,meta)
    reader = Collector(producer.path,tmp_path/"monitor.sqlite")
    return producer, reader


def test_readonly_and_restarts(feed):
    source,reader=feed
    source.publish(2,now=10)
    with closing(connect_readonly(source.path)) as db:
        with pytest.raises(sqlite3.OperationalError,match="readonly"):
            db.execute("DELETE FROM events")
    assert reader.poll(now=20)==2
    assert reader.poll(now=80)==0
    status,rows=reader.snapshot(4,now=80)
    assert status["count"]==2 and status["success"]==80 and status["latest"]==20
    assert rows.record.tolist()==[2,4] and rows.picked.tolist()==[20,20]
    assert json.loads(rows.measurements[0])["S001"] is None
    assert rows.test_time.nunique()==1
    assert source.publish(5,now=90,initial=True)==2
    restarted=Collector(source.path,reader.local)
    source.publish(now=100)
    assert restarted.poll(now=140)==1
    assert restarted.snapshot(4,now=141)[1].record.tolist()==[1,2,4]


def test_idle_stale_recovery_and_completion(feed):
    source,reader=feed
    source.publish(now=0)
    reader.poll(now=5)
    reader.poll(now=65)
    assert reader.snapshot(4,now=124)[0]["state"]=="Receiving"
    reader.poll(now=125)
    assert reader.snapshot(4,now=125)[0]["state"]=="Stale feed"
    source.publish(now=135)
    reader.poll(now=185)
    assert reader.snapshot(4,now=185)[0]["state"]=="Receiving"
    source.publish(20,now=200)
    assert reader.poll(now=245)==2
    assert reader.poll(now=425)==0
    assert reader.snapshot(4,now=425)[0]["state"]=="Replay complete"


def test_failure_and_recovery(feed):
    source,reader=feed
    source.publish(now=1)
    reader.poll(now=5)
    reader.source=source.path.with_name("missing.sqlite")
    assert reader.poll(now=65)==0
    status,rows=reader.snapshot(4,now=65)
    assert status["state"]=="Check failed" and status["success"]==5 and len(rows)==1
    assert not reader.source.exists()
    reader.source=source.path
    source.publish(2,now=90)
    assert reader.poll(now=125)==2
    status,rows=reader.snapshot(4,now=125)
    assert status["error"] is None and rows.record.is_unique and len(rows)==3
    assert reader.snapshot(4,now=246)[0]["state"]=="Check failed"


def test_live_controls_and_warning(feed,monkeypatch):
    from types import SimpleNamespace
    from threading import Event
    from time import time
    from streamlit.testing.v1 import AppTest
    import fabsignal.live as ui
    src,reader=feed
    src.publish(now=time()-150)
    reader.poll(now=time()-145)
    reader.poll()
    stub=SimpleNamespace(reader=reader,paused=Event(),total=4,source_error=None)
    monkeypatch.setattr(ui,"service",lambda:stub)
    page=AppTest.from_file("../app.py",default_timeout=120).run()
    page.segmented_control[0].set_value("Live feed").run()
    assert not page.exception and "Stale feed" in page.warning[0].value
    page.button[0].click().run()
    assert stub.paused.is_set() and page.button[0].label=="Resume source"
    page.button[0].click().run()
    assert not stub.paused.is_set()
    src.publish()
    reader.poll()
    page.run()
    assert not page.warning and not page.exception and page.metric[1].value=="2"
