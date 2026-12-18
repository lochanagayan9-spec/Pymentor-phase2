# PyMentor - Phase 2 (BCS515B): rule-based knowledge agent, NO AI API, works offline

A knowledge-based chatbot for core Python concepts. It never calls an AI API or runs an AI model.
It answers by **unification + backward chaining** over facts and first-order rules, asks
**follow-up questions** when a fact is missing, never invents an answer, and explains itself with **"Why?"**.

## Run (offline)
```
cd phase2
pip install -r requirements.txt
uvicorn app.server:app --reload          # open http://127.0.0.1:8000  (UI reused from phase1)
python -m unittest tests.test_engine     # 13 unit tests
python run_queries.py                    # the 10 evaluation queries -> results/phase2_results.json
```
Switch the internet off and run it again: it still works.

## The four parts
| Part | File | What it does |
|---|---|---|
| 1 Intent recognition | `app/intents.py` | regex + keyword signals + TF-IDF/cosine similarity (pure Python); below a threshold -> `out_of_domain` |
| 2 Knowledge base | `kb/knowledge_base.py` | facts + 24 rules with variables (hashability, complexity, exceptions, Python traps...) |
| 3 Inference engine | `engine/engine.py` | own `unify()` (with occurs check), `backward_chain()`, `forward_chain()`, `proof_tree()` |
| 4 Dialogue + explanation | `app/chatbot.py` | session memory, follow-up questions, "Why?" proof trees |

Try: `Can a tuple containing a list be a dict key?`, `Is a tuple hashable?` (the bot asks a follow-up), then `why?`,
`Can except LookupError catch KeyError?`, `Explain the foo_bar_v3 library.` (-> "I don't know").

## Report generation
```
python -m tools.run_phase1      # (needs Phase 1 running + API key) -> results/phase1_results.json ; then set correct=true/false
python -m tools.build_report    # -> report/Phase2_Report.pdf  (resolution, forward/backward trees, tables)
```
Edit `tools/report_config.json` first (names, USNs, GitHub links).
