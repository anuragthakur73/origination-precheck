# run: python -m eval.speed
# How long the pre-check's rules take on this machine: every golden run through the whole workflow, 20 times each. No model is called:
# the answers about officers' notes are the recorded ones, so their real waiting time is not in these figures.
import statistics, time
from langgraph.checkpoint.memory import InMemorySaver
from eval import recorded
from eval.run_eval import D, golden
from precheck import graph as G
from precheck.rules import SnapshotRules

def times(repeat: int = 20) -> dict[str, list[float]]:
    """Milliseconds of each run, by golden file and date. One unmeasured pass first, so that loading is not counted."""
    onea = recorded.RecordedOneA()
    app, runs, out = G.build(SnapshotRules(), InMemorySaver(), onea), list(golden()), {}
    for i in range(repeat + 1):
        for g, e in runs:
            t0 = time.perf_counter()
            thread = G.new_thread(g["golden_id"])
            G.start(app, G.intake(g["file"], onea if g["file"].get("notes") else None, D(e["as_on"])), thread)
            while (q := G.paused(app, thread)):
                G.resume(app, thread, {x["id"]: None for x in q["questions"]})
            if i:
                out.setdefault(f'{g["golden_id"]}@{e["as_on"]}', []).append(1000 * (time.perf_counter() - t0))
    return out

if __name__ == "__main__":
    t = times()
    every, middle = sorted(x for v in t.values() for x in v), {k: statistics.median(v) for k, v in t.items()}
    slow = max(middle, key=middle.get)
    print(f"{len(t)} golden runs, {len(every)} timings: median {statistics.median(every):.0f} ms, 95 in 100 within "
          f"{every[int(0.95 * len(every))]:.0f} ms; slowest file {slow}, median {middle[slow]:.0f} ms; "
          f"{sum(m > 100 for m in middle.values())} files above 100 ms")
