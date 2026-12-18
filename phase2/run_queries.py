"""python run_queries.py  -> runs the 10 queries on Phase 2, writes results/phase2_results.json"""
from tools.evaluate import *   # noqa
import runpy
runpy.run_module("tools.evaluate", run_name="__main__")
