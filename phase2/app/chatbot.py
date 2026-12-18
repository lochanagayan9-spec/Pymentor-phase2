"""
Parts 1+4 glue: intent -> goal -> inference engine -> answer + explanation.
Offline, rule-based. The bot NEVER invents an answer: if the knowledge base cannot
prove something it says so (or asks the user for the missing fact).
"""
import re
from typing import Dict

from app.intents import (recognise_intent, find_types, find_errors, has_code)
from engine.engine import prove, proof_tree, tree_lines, fmt
from kb.knowledge_base import FACTS, RULES, ASKABLE, LIB

SESSIONS: Dict[str, dict] = {}
YES = re.compile(r"^\s*(y|yes|yeah|yep|yup|sure|correct|true|all of them)\b", re.I)
NO = re.compile(r"^\s*(n|no|nope|nah|false|not really)\b", re.I)
HELP = ("I'm **PyMentor (rule-based, offline)**. I can answer from my knowledge base about:\n"
        "- hashability: *Can a list be a dict key?*  *Is a tuple hashable?*\n"
        "- mutability: *Is a string mutable?*\n"
        "- time complexity: *How fast is append / lookup / `in` / insert at front?*\n"
        "- exceptions: *Can `except LookupError` catch `KeyError`?*  *Why do I get a KeyError?*\n"
        "- `is` vs `==`, mutable default arguments, generators, context managers, "
        "closures in loops, modifying a list while iterating, and a few stdlib modules.\n\n"
        "Ask **Why?** after any answer to see the rules I used.")


def _session(sid):
    return SESSIONS.setdefault(sid, {"facts": [], "pending": None, "last": None, "n": 0})


def _facts(s):
    return FACTS + s["facts"]


def _add(s, fact):
    if fact not in s["facts"]:
        s["facts"].append(fact)


def _reason(tree):
    names = []

    def walk(n):
        if n["by"] == "rule":
            names.append(f"**{n['rule'].name}** ({n['rule'].description})")
        for c in n["children"]:
            walk(c)
    walk(tree)
    return " → ".join(names)


def _done(s, text, goal, tree, status="success"):
    s["last"] = {"goal": goal, "tree": tree}
    return {"response": text, "status": status}


def _prove_tree(s, goal):
    F = _facts(s)
    ok, th, trace, missing = prove(goal, F, RULES, ASKABLE)
    return ok, proof_tree(goal, F, RULES), missing


# ---------------------------------------------------------------- subjects
def _subject(s, text, intent):
    """Return (subject_name, needs_follow_up_obj) from the user's wording."""
    low = text.lower()
    m = re.search(r"\b(tuple|frozenset)\b.{0,30}?\b(contain\w*|with|has|having|holding|which has|inside|of)\b.{0,15}?"
                  r"\b(list|dict|set|dictionary)\b", low)
    if m and not re.search(r"tuple\s+of\s+(int|number|str|string)", low):
        s["n"] += 1
        o = f"{m.group(1)}_obj{s['n']}"
        _add(s, ("instance_of", o, m.group(1)))
        _add(s, ("contains", o, "list" if m.group(3) in ("list",) else ("dict" if m.group(3).startswith("dict") else "set")))
        return o
    m = re.search(r"\b(tuple|frozenset)s?\s+of\s+(ints?|integers|numbers|strings?|strs?|floats?)", low)
    if m:
        s["n"] += 1
        o = f"{m.group(1)}_obj{s['n']}"
        _add(s, ("instance_of", o, m.group(1)))
        _add(s, ("all_hashable_elements", o))
        return o
    types = find_types(text)
    if intent == "dict_key" and len(types) > 1 and "dict" in types:
        types.remove("dict")
    if intent == "set_member" and len(types) > 1 and "set" in types:
        types.remove("set")
    if not types:
        return None
    t = types[0]
    if t in ("tuple", "frozenset"):          # contents unknown -> make an object, may ask
        s["n"] += 1
        o = f"{t}_obj{s['n']}"
        _add(s, ("instance_of", o, t))
        return o
    return t


def _ask(s, missing, redo):
    g = missing[0]
    spec = ASKABLE[g[0]]
    s["pending"] = {"kind": "fact", "goal": g, "redo": redo}
    return {"response": "I need one more fact to decide this: " + spec["question"], "status": "needs_info"}


def _answer_hash(s, text, intent, subj=None):
    subj = subj or _subject(s, text, intent)
    if subj is None:
        s["pending"] = {"kind": "type", "redo": (intent, text)}
        return {"response": "Which type or object do you mean (list, tuple, dict, set, str, int ...)?",
                "status": "needs_info"}
    label = re.sub(r"^(\w+?)_obj\d+$", r"your \1", subj)
    pos = {"dict_key": "can_be_dict_key", "set_member": "can_be_set_member", "hashable": "hashable"}[intent]
    what = {"dict_key": "a dictionary key", "set_member": "a set member", "hashable": "hashable"}[intent]
    ok, tree, missing = _prove_tree(s, (pos, subj))
    if ok:
        txt = (f"**Yes** — `{label}` is hashable, so it can be used as {what}." if intent != "hashable"
               else f"**Yes** — `{label}` is hashable.")
        return _done(s, txt + f"\n\n*Reason:* {_reason(tree)}.", (pos, subj), tree)
    ok2, tree2, _ = _prove_tree(s, ("unhashable", subj))
    if ok2:
        txt = (f"**No** — `{label}` is unhashable, so it cannot be {what}." if intent != "hashable"
               else f"**No** — `{label}` is not hashable (it is unhashable).")
        return _done(s, txt + f"\n\n*Reason:* {_reason(tree2)}.", ("unhashable", subj), tree2)
    if missing:
        return _ask(s, missing, (intent, text, subj))
    return _done(s, f"**I can't prove that** `{label}` is hashable from my knowledge base, and I can't prove it is "
                    "unhashable either, so I won't guess.", (pos, subj), tree, "unknown")


def _answer_mutable(s, text):
    types = find_types(text)
    if not types:
        return {"response": "Which type are you asking about?", "status": "needs_info"}
    t = types[0]
    for pred, word in (("mutable", "mutable"), ("immutable", "immutable")):
        ok, tree, _ = _prove_tree(s, (pred, t))
        if ok:
            return _done(s, f"`{t}` is **{word}**.\n\n*Reason:* it is a known fact in my knowledge base "
                            f"(`{pred}({t})`).", (pred, t), tree)
    return _done(s, f"I have no fact about whether `{t}` is mutable, so I can't say.", ("mutable", t),
                 proof_tree(("mutable", t), _facts(s), RULES), "unknown")


OPS = [("insert_front_cost", r"(insert|add|prepend|push|pop\s*\(0\)|popleft).*(front|beginning|start|head|0\b)|popleft|pop\s*\(\s*0\s*\)", "inserting at the front"),
       ("membership_cost", r"\bin\b operator|membership|\bcontains?\b|searching|`in`|\bin operator|check if .* in\b|x in ", "an `in` membership test"),
       ("append_cost", r"append|add to the end|push", "appending"),
       ("lookup_cost", r"look\s*up|lookup|index|access|\bget\b|retriev|find a key", "lookup")]


def _answer_complexity(s, text):
    low = text.lower()
    op = next(((p, w) for p, rx, w in OPS if re.search(rx, low)), None)
    if not op:
        return {"response": "Which operation: append, lookup/index, membership (`in`) or insert at the front?",
                "status": "needs_info"}
    types = find_types(text)
    if not types:
        s["pending"] = {"kind": "type", "redo": ("complexity", text)}
        return {"response": "Which data structure do you mean (list, dict, set, deque)?", "status": "needs_info"}
    lines, tree, goal = [], None, None
    for t in types:
        ok, th, _, _ = prove((op[0], t, "?c"), _facts(s), RULES)
        if ok:
            c = th["?c"]
            lines.append(f"{op[1].capitalize()} on a `{t}` is **{c}**.")
            goal = (op[0], t, c)
            tree = proof_tree(goal, _facts(s), RULES)
        else:
            lines.append(f"I have no verified complexity for {op[1]} on a `{t}`, so I won't guess.")
    status = "success" if tree else "unknown"
    txt = "\n".join(lines) + (f"\n\n*Reason:* {_reason(tree)}." if tree else "")
    return _done(s, txt, goal, tree, status) if tree else {"response": txt, "status": status}


def _answer_catch(s, text):
    errs = find_errors(text)
    if len(errs) < 2:
        return {"response": "Name both the handler and the error, e.g. *Can `except LookupError` catch `KeyError`?*",
                "status": "needs_info"}
    m = re.search(r"except\s+(\w+)", text)
    if m and m.group(1) in errs:
        h = m.group(1)
        e = next(x for x in errs if x != h)
    elif re.search(r"subclass", text.lower()):
        e, h = errs[0], errs[1]
    else:
        h, e = errs[0], errs[1]
    if h == e:
        return _done(s, f"**Yes** — `except {h}` catches `{e}` (same class).", ("can_catch", h, e),
                     proof_tree(("subclass", e, h), _facts(s), RULES))
    ok, tree, _ = _prove_tree(s, ("can_catch", h, e))
    if ok and re.search(r"subclass", text.lower()):
        return _done(s, f"**Yes** — `{e}` is a subclass of `{h}`.\n\n*Reason:* {_reason(tree)}.", ("can_catch", h, e), tree)
    if ok:
        return _done(s, f"**Yes** — `except {h}` catches `{e}`, because `{e}` is a subclass of `{h}`.\n\n"
                        f"*Reason:* {_reason(tree)}.", ("can_catch", h, e), tree)
    return _done(s, f"**No** — I cannot show that `{e}` is a subclass of `{h}`, so `except {h}` will not catch it.",
                 ("can_catch", h, e), tree, "success")


def _answer_error(s, text):
    errs = find_errors(text)
    if not errs:
        s["pending"] = {"kind": "error"}
        return {"response": "Which exception do you see (e.g. KeyError, TypeError, IndexError)? "
                            "Paste the last line of the traceback.", "status": "needs_info"}
    e = errs[0]
    ok, th, _, _ = prove(("raised_when", e, "?c"), _facts(s), RULES)
    if ok:
        return _done(s, f"`{e}` is raised when {th['?c']}", ("raised_when", e, th["?c"]),
                     proof_tree(("raised_when", e, th["?c"]), _facts(s), RULES))
    return {"response": f"I have no entry for `{e}` in my knowledge base, so I can't explain it.", "status": "unknown"}


def _answer_identity(s, text):
    m = re.search(r"\b(None|True|False)\b", text)
    low = text.lower()
    if m:
        v, goal, ans = m.group(1), "use_is", "`is`"
    elif re.search(r"number|integer|\bint\b|\d", low):
        v, goal, ans = "number", "use_eq", "`==`"
    elif re.search(r"string|\bstr\b|text", low):
        v, goal, ans = "string", "use_eq", "`==`"
    else:
        s["pending"] = {"kind": "value"}
        return {"response": "What are you comparing against: None / True / False, a number, or a string?",
                "status": "needs_info"}
    ok, tree, _ = _prove_tree(s, (goal, v))
    return _done(s, f"Use {ans} when comparing with `{v}`.\n\n*Reason:* {_reason(tree)}.", (goal, v), tree)


def _answer_code(s, text, intent):
    c = has_code(text)
    if intent == "mutable_default":
        fn = c["default"].group(1)
        lit = c["default"].group(3)
        t = {"[]": "list", "list()": "list", "{}": "dict", "dict()": "dict", "set()": "set"}[lit]
        _add(s, ("default_arg", fn, t))
        ok, tree, _ = _prove_tree(s, ("shared_state_bug", fn))
        return _done(s, f"**Yes, that is the mutable-default-argument trap.** The default `{c['default'].group(2)}={lit}` is "
                        f"created **once** when `{fn}` is defined and is shared by every call.\n\n"
                        f"**Fix:** use `{c['default'].group(2)}=None` and create a new `{t}` inside the function.\n\n"
                        f"*Reason:* {_reason(tree)}.", ("shared_state_bug", fn), tree)
    if intent == "generator":
        fn = c["def"].group(1) if c["def"] else "your_function"
        if c["yield"]:
            _add(s, ("uses_keyword", fn, "yield"))
        ok, tree, _ = _prove_tree(s, ("lazy", fn))
        if ok:
            return _done(s, f"**Yes** — `{fn}` contains `yield`, so it is a generator and evaluates lazily.\n\n"
                            f"*Reason:* {_reason(tree)}.", ("lazy", fn), tree)
        return _done(s, f"**No** — `{fn}` has no `yield`, so it is an ordinary function.", ("lazy", fn), tree)
    if intent == "context_manager":
        cls = c["cm_class"].group(1) if c["cm_class"] else "YourClass"
        if c["enter"]:
            _add(s, ("defines", cls, "__enter__"))
        if c["exit"]:
            _add(s, ("defines", cls, "__exit__"))
        ok, tree, _ = _prove_tree(s, ("context_manager", cls))
        if ok:
            return _done(s, f"**Yes** — `{cls}` defines `__enter__` and `__exit__`, so it works with `with`.\n\n"
                            f"*Reason:* {_reason(tree)}.", ("context_manager", cls), tree)
        return _done(s, f"**No** — `{cls}` must define **both** `__enter__` and `__exit__`.", ("context_manager", cls), tree)
    if intent == "closure":
        _add(s, ("closure_in_loop", "your_loop"))
        ok, tree, _ = _prove_tree(s, ("late_binding_bug", "your_loop"))
        return _done(s, "**Yes — late-binding closure bug.** Every lambda created in the loop captures the *variable*, not its "
                        "value, so they all see the final value.\n\n**Fix:** bind it as a default: `lambda i=i: ...`.\n\n"
                        f"*Reason:* {_reason(tree)}.", ("late_binding_bug", "your_loop"), tree)
    if intent == "modify_iter":
        t = "dict" if re.search(r"dict|\.items\(|\{", text) else "set" if "set" in text.lower() else "list"
        _add(s, ("modifies_while_iterating", "your_loop", t))
        ok, tree, _ = _prove_tree(s, ("iteration_bug", "your_loop"))
        return _done(s, f"**Yes — you are changing a `{t}` while iterating over it**, which skips elements (or raises "
                        "RuntimeError for dict/set).\n\n**Fix:** iterate over a copy (`for x in lst[:]`) or build a new "
                        f"collection.\n\n*Reason:* {_reason(tree)}.", ("iteration_bug", "your_loop"), tree)


def _answer_no_code(s, intent):
    hints = {
        "mutable_default": "Paste the `def` line of your function (e.g. `def f(x, items=[]):`) so I can check the default argument.",
        "generator": "A function that contains `yield` is a **generator**: it is lazy and produces values one at a time. "
                     "Paste your function and I'll check it.",
        "context_manager": "A class is a **context manager** when it defines both `__enter__` and `__exit__`. Paste your class to check it.",
        "closure": "Paste the loop with the `lambda` so I can check for the late-binding closure trap.",
        "modify_iter": "Paste the loop so I can check whether you modify the collection while iterating over it.",
    }
    return {"response": hints[intent], "status": "needs_info"}


def _answer_library(s, text):
    m = re.search(r"(?:library|module|package)\s+(?:called\s+|named\s+)?([A-Za-z_]\w*)", text) or \
        re.search(r"\b([A-Za-z_]\w*)\s+(?:library|module|package)", text)
    cands = [m.group(1)] if m else []
    cands += re.findall(r"\b\w+_\w+\b", text)
    name = next((c for c in cands if c.lower() not in ("the", "this", "python", "a", "that", "standard", "explain", "tell")), None)
    for k in LIB:
        if k in text.lower():
            name = k
    if not name:
        return {"response": "Which library or module do you mean?", "status": "needs_info"}
    ok, th, _, _ = prove(("desc", name.lower(), "?d"), _facts(s), RULES)
    if ok:
        return _done(s, f"**{name}**: {th['?d']}", ("desc", name.lower(), th["?d"]),
                     proof_tree(("desc", name.lower(), th["?d"]), _facts(s), RULES))
    return {"response": f"I don't know `{name}` — it is not in my knowledge base, so I won't guess what it does.",
            "status": "unknown"}


def _why(s):
    if not s["last"]:
        return {"response": "There is nothing to explain yet — ask me a question first.", "status": "success"}
    g, tree = s["last"]["goal"], s["last"]["tree"]
    lines = "\n".join(tree_lines(tree, 0, md=True))
    return {"response": f"**Why?** I proved/checked `{fmt(g)}` by working backwards from the question to known facts "
                        f"(backward chaining):\n\n{lines}", "status": "success"}


def _dispatch(s, text, intent):
    if intent in ("dict_key", "set_member", "hashable"):
        return _answer_hash(s, text, intent)
    if intent == "mutable":
        return _answer_mutable(s, text)
    if intent == "complexity":
        return _answer_complexity(s, text)
    if intent == "exception_catch":
        return _answer_catch(s, text)
    if intent == "error_cause":
        return _answer_error(s, text)
    if intent == "identity":
        return _answer_identity(s, text)
    if intent in ("mutable_default", "generator", "context_manager", "closure", "modify_iter"):
        c = has_code(text)
        have = {"mutable_default": c["default"], "generator": c["def"], "context_manager": c["enter"] or c["exit"],
                "closure": c["lambda_loop"], "modify_iter": c["mod_iter"]}[intent]
        return _answer_code(s, text, intent) if have else _answer_no_code(s, intent)
    if intent == "library":
        return _answer_library(s, text)
    if intent == "why":
        return _why(s)
    if intent == "greeting":
        return {"response": HELP, "status": "success"}
    return {"response": "That looks outside my domain (core Python concepts), so I won't guess. " +
                        "Try asking about hashability, mutability, complexity, exceptions, or Python traps — "
                        "type **help** to see what I can answer.", "status": "out_of_domain"}


def respond(session_id: str, message: str) -> dict:
    s = _session(session_id)
    text = message.strip()
    p = s["pending"]
    if p:
        s["pending"] = None
        if p["kind"] == "fact":
            spec = ASKABLE[p["goal"][0]]
            obj = p["goal"][1]
            if YES.match(text) or NO.match(text):
                for f in (spec["yes"] if YES.match(text) else spec["no"])(obj):
                    _add(s, f)
                return _answer_hash(s, p["redo"][1], p["redo"][0], p["redo"][2])
        elif p["kind"] == "type" and find_types(text):
            return _dispatch(s, p["redo"][1] + " " + text, p["redo"][0])
        elif p["kind"] == "error" and find_errors(text):
            return _answer_error(s, text)
        elif p["kind"] == "value":
            return _answer_identity(s, text + " compare")
        # anything else: treat as a brand-new question
    intent, conf = recognise_intent(text)
    if re.match(r"^\s*(and|what about|how about)\b", text.lower()) and s.get("ctx") and find_types(text):
        from app.intents import TYPE_WORDS
        base = " ".join(w for w in s["ctx"][1].split() if w.lower().strip("?.,") not in TYPE_WORDS)
        intent, text = s["ctx"][0], base + " " + text
    res = _dispatch(s, text, intent)
    if res["status"] in ("success", "unknown"):
        s["ctx"] = (intent, text)
    res["intent"], res["confidence"] = intent, round(conf, 3)
    return res
