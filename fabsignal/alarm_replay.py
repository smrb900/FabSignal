"""Stress-test alarm workload in an isolated local store with no manual actions."""
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import load
from .alarms import snapshot
from .feed import Collector, Simulator


def run():
    x, meta = load()
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        source = Simulator(folder/"source.sqlite", x, meta)
        reader = Collector(source.path, folder/"monitor.sqlite")
        source.publish(len(meta))
        if reader.poll() != len(meta):
            raise RuntimeError("Incomplete replay")
        total, cursor, limits, _, cases, history = snapshot(reader.local)
        assert total == cursor == len(meta)
        print(f"{total} records, {len(limits)} eligible signals, {len(cases)} open incidents")
        print(cases.phase.value_counts().to_string())
        print("Transitions into critical status or changes of critical pattern")
        print(history.loc[history.action.eq("Critical"), "note"].value_counts().to_string())


if __name__ == "__main__":
    run()
