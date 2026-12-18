"""
Run the SAME 10 queries on your Phase 1 (API) chatbot and save answers + timings.
1) Start Phase 1 in another terminal (needs internet + API key):  uvicorn app.main:app   (from repo root)
2) python -m tools.run_phase1 [http://127.0.0.1:8000]
3) Open results/phase1_results.json and set "correct": true/false for each answer yourself.
"""
import json, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
qs = json.loads((ROOT / "queries.json").read_text(encoding="utf8"))
out = []
for i, q in enumerate(qs, 1):
    body = json.dumps({"message": q["query"], "session_id": f"p1-eval-{i}"}).encode()
    req = urllib.request.Request(base + "/api/chat", body, {"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        ans = json.loads(urllib.request.urlopen(req, timeout=60).read())["response"]
    except Exception as e:
        ans = f"ERROR: {e}"
    out.append({"n": i, "query": q["query"], "answer": ans, "time_s": time.perf_counter() - t0, "correct": None})
    print(i, f"{out[-1]['time_s']:.2f}s", ans[:80].replace("\n", " "))
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results" / "phase1_results.json").write_text(json.dumps(out, indent=1), encoding="utf8")
print("Saved results/phase1_results.json  -> now set correct=true/false for each row.")
