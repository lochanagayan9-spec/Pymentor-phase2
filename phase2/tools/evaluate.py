"""Runs the 10 queries through the Phase 2 bot (fresh session each), times them, auto-grades."""
import json, time
from pathlib import Path
from app.chatbot import respond

ROOT = Path(__file__).resolve().parents[1]


def grade(q, answer):
    a = answer.lower()
    return all(k in a for k in q["expect"]) and not any(k in a for k in q.get("reject", []))


def run_phase2():
    qs = json.loads((ROOT / "queries.json").read_text(encoding="utf8"))
    rows = []
    for i, q in enumerate(qs, 1):
        t0 = time.perf_counter()
        r = respond(f"eval-{i}", q["query"])
        dt = time.perf_counter() - t0
        rows.append({"n": i, "kind": q["kind"], "query": q["query"], "expected": q["expected"],
                     "answer": r["response"], "status": r["status"], "time_s": dt,
                     "correct": grade(q, r["response"])})
    return rows


if __name__ == "__main__":
    rows = run_phase2()
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "phase2_results.json").write_text(json.dumps(rows, indent=1), encoding="utf8")
    for r in rows:
        print(r["n"], "OK " if r["correct"] else "BAD", f"{r['time_s']*1000:.2f} ms |", r["query"])
    print("correct:", sum(r["correct"] for r in rows), "/ 10   avg s:", sum(r["time_s"] for r in rows) / len(rows))
