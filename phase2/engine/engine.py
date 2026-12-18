"""
Inference engine for PyMentor Phase 2 (pure Python, offline, no AI model/API).

Representation
    Fact : ('hashable', 'int')                 tuple, first item = predicate
    Var  : strings starting with '?'           '?x', '?t'
    Rule : Rule(head=('hashable','?x'), body=[('immutable','?x'), ('atomic','?x')])
"""
from dataclasses import dataclass
from itertools import count
from typing import Dict, Iterator, List, Optional, Tuple

Atom = Tuple
Subst = Dict[str, object]


@dataclass
class Rule:
    head: Atom
    body: List[Atom]
    name: str = ""
    description: str = ""

    def __str__(self):
        return f"{self.name}: {fmt(self.head)} :- " + ", ".join(fmt(b) for b in self.body)


def fmt(a) -> str:
    if isinstance(a, tuple):
        return f"{a[0]}({', '.join(str(clean(x)) for x in a[1:])})"
    return str(a)


def is_var(t) -> bool:
    return isinstance(t, str) and t.startswith("?")


# ----------------------------------------------------------------- unification
def unify(x, y, theta: Optional[Subst]) -> Optional[Subst]:
    """Most general unifier of x and y extending theta, or None on failure.
    unify(('cie','?x',22), ('cie','Ananya',22), {}) -> {'?x': 'Ananya'}"""
    if theta is None:
        return None
    if x == y:
        return theta
    if is_var(x):
        return _unify_var(x, y, theta)
    if is_var(y):
        return _unify_var(y, x, theta)
    if isinstance(x, tuple) and isinstance(y, tuple):
        if len(x) != len(y):
            return None
        for a, b in zip(x, y):                      # element by element
            theta = unify(a, b, theta)
            if theta is None:
                return None
        return theta
    return None                                     # two different constants


def _unify_var(var, val, theta):
    if var in theta:                                # already bound -> unify the binding
        return unify(theta[var], val, theta)
    if is_var(val) and val in theta:                # val is a bound variable
        return unify(var, theta[val], theta)
    if _occurs(var, val, theta):                    # occurs check
        return None
    new = dict(theta)
    new[var] = val
    return new


def _occurs(var, term, theta) -> bool:
    if var == term:
        return True
    if is_var(term) and term in theta:
        return _occurs(var, theta[term], theta)
    if isinstance(term, tuple):
        return any(_occurs(var, t, theta) for t in term)
    return False


def subst(theta: Subst, term):
    """Apply substitution fully (follows chains ?x -> ?y -> const)."""
    if is_var(term):
        return subst(theta, theta[term]) if term in theta else term
    if isinstance(term, tuple):
        return tuple(subst(theta, t) for t in term)
    return term


_ids = count(1)


def standardize_apart(rule: Rule) -> Rule:
    """Rename a rule's variables to fresh ones so recursive uses do not clash."""
    n = next(_ids)
    ren = lambda t: (f"{t}_{n}" if is_var(t) else (tuple(ren(i) for i in t) if isinstance(t, tuple) else t))
    return Rule(ren(rule.head), [ren(b) for b in rule.body], rule.name, rule.description)


# ------------------------------------------------------------- built-in tests
BUILTINS = {
    "ge": lambda a, b: a >= b, "gt": lambda a, b: a > b,
    "le": lambda a, b: a <= b, "lt": lambda a, b: a < b,
    "neq": lambda a, b: a != b, "eq": lambda a, b: a == b,
}


# -------------------------------------------------------------- backward chain
def backward_chain(goal: Atom, kb_facts: List[Atom], kb_rules: List[Rule],
                   theta: Optional[Subst] = None, trace: Optional[list] = None,
                   missing: Optional[list] = None, askable=(), depth: int = 0,
                   _stack=None) -> Iterator[Subst]:
    """Goal-directed proof (SLD-style). Yields every substitution proving `goal`.

    trace   : list that receives proof steps (dicts) -> used for "Why?" and trees
    missing : if given, goals whose predicate is in `askable` and that no fact
              matches are appended here (the bot then asks the user a follow-up)
    """
    theta = {} if theta is None else theta
    trace = [] if trace is None else trace
    _stack = [] if _stack is None else _stack
    g = subst(theta, goal)
    pad = depth
    if depth > 25:
        return

    # built-in comparison, e.g. ('ge', 20, 20)
    if g[0] in BUILTINS:
        if all(not is_var(a) for a in g[1:]) and BUILTINS[g[0]](*g[1:]):
            trace.append({"depth": pad, "kind": "builtin", "goal": g, "result": "YES"})
            yield theta
        return

    if g in _stack:                                  # cycle guard
        return
    _stack = _stack + [g]

    # 1) match known facts
    found_fact = False
    for f in kb_facts:
        t2 = unify(g, f, dict(theta))
        if t2 is not None:
            found_fact = True
            trace.append({"depth": pad, "kind": "fact", "goal": g, "fact": f,
                          "theta": _delta(theta, t2), "result": "YES"})
            yield t2

    # 2) try each rule whose head unifies with the goal
    for rule in kb_rules:
        r = standardize_apart(rule)
        t2 = unify(g, r.head, dict(theta))
        if t2 is None:
            continue
        trace.append({"depth": pad, "kind": "rule", "goal": g, "rule": rule,
                      "theta": _delta(theta, t2), "result": "TRY"})
        yield from _prove_all(r.body, kb_facts, kb_rules, t2, trace, missing,
                              askable, depth + 1, _stack)

    # 3) nothing matched: maybe the user can supply the fact
    if missing is not None and not found_fact and g[0] in askable and g not in missing:
        missing.append(g)


def _prove_all(goals, facts, rules, theta, trace, missing, askable, depth, stack):
    if not goals:
        yield theta
        return
    first, rest = goals[0], goals[1:]
    for t2 in backward_chain(first, facts, rules, theta, trace, missing, askable, depth, stack):
        yield from _prove_all(rest, facts, rules, t2, trace, missing, askable, depth, stack)


def _delta(old, new):
    return {k: v for k, v in new.items() if k not in old}


def prove(goal, facts, rules, askable=()):
    """Convenience: returns (proved?, theta, trace, missing)."""
    trace, missing = [], []
    for th in backward_chain(goal, facts, rules, {}, trace, missing, askable):
        return True, th, trace, missing
    return False, None, trace, missing


# --------------------------------------------------------------- forward chain
def forward_chain(kb_facts: List[Atom], kb_rules: List[Rule],
                  query: Optional[Atom] = None, trace: Optional[list] = None):
    """Data-driven closure. Each pass ("level") fires every rule whose body is
    satisfied by the facts known at the start of the pass. Returns the full fact
    set (list). If `query` is given, stops as soon as it is derived.
    trace receives dicts: {'level', 'rule', 'theta', 'derived'}."""
    known = list(kb_facts)
    level = 0
    while True:
        level += 1
        new_items = []
        snapshot = list(known)
        for rule in kb_rules:
            for th in _match_body(rule.body, snapshot, {}):
                derived = subst(th, rule.head)
                if any(is_var(x) for x in derived[1:]):
                    continue                          # unsafe rule, skip
                if derived not in known and derived not in [d for d, _, _ in new_items]:
                    new_items.append((derived, rule, th))
        if not new_items:
            return known
        for derived, rule, th in new_items:
            known.append(derived)
            if trace is not None:
                trace.append({"level": level, "rule": rule, "theta": th, "derived": derived})
        if query is not None and any(unify(query, k, {}) is not None for k in known):
            return known


def _match_body(body, facts, theta):
    if not body:
        yield theta
        return
    first, rest = body[0], body[1:]
    if first[0] in BUILTINS:
        g = subst(theta, first)
        if all(not is_var(a) for a in g[1:]) and BUILTINS[g[0]](*g[1:]):
            yield from _match_body(rest, facts, theta)
        return
    for f in facts:
        t2 = unify(first, f, dict(theta))
        if t2 is not None:
            yield from _match_body(rest, facts, t2)


# ------------------------------------------------------------- proof trees
import re as _re


def clean(v: str) -> str:
    """'?x_12' -> '?x' (for display)."""
    return _re.sub(r"_\d+$", "", v) if isinstance(v, str) else v


def proof_tree(goal: Atom, kb_facts, kb_rules, depth=0, _stack=None) -> dict:
    """Backward-chaining proof (or failure) tree for a goal.
    Node = {'goal','status':'YES'|'NO','by':'fact'|'rule'|'builtin'|None,
            'rule','theta','children':[...]}.  Used for "Why?" and for the report."""
    _stack = _stack or []
    node = {"goal": goal, "status": "NO", "by": None, "rule": None, "theta": {}, "children": [],
            "attempts": []}
    if goal[0] in BUILTINS:
        ok = all(not is_var(a) for a in goal[1:]) and BUILTINS[goal[0]](*goal[1:])
        node.update(status="YES" if ok else "NO", by="builtin")
        return node
    if goal in _stack or depth > 25:
        return node
    for f in kb_facts:
        th = unify(goal, f, {})
        if th is not None:
            node.update(status="YES", by="fact", theta=th, goal=subst(th, goal))
            return node
    stack = _stack + [goal]
    for rule in kb_rules:
        r = standardize_apart(rule)
        th0 = unify(goal, r.head, {})
        if th0 is None:
            continue
        sols = list(_first(_prove_all(r.body, kb_facts, kb_rules, th0, [], None, (), 1, stack)))
        if sols:
            th = sols[0]
            kids = [proof_tree(subst(th, b), kb_facts, kb_rules, depth + 1, stack) for b in r.body]
            shown = {clean(k): subst(th, v) for k, v in th.items()
                     if _re.sub(r"_\d+$", "", k) in {_re.sub(r"_\d+$", "", x) for x in _vars(rule)}}
            node.update(status="YES", by="rule", rule=rule, theta=shown, children=kids,
                        goal=subst(th, goal))
            return node
        # rule applicable but a body goal fails: record where
        th, kids, failed = th0, [], None
        for b in r.body:
            g2 = subst(th, b)
            s2 = list(_first(backward_chain(g2, kb_facts, kb_rules, th, [], None, (), depth + 1, stack)))
            if s2:
                kids.append(proof_tree(subst(s2[0], g2), kb_facts, kb_rules, depth + 1, stack))
                th = s2[0]
            else:
                kids.append(proof_tree(g2, kb_facts, kb_rules, depth + 1, stack))
                failed = g2
                break
        shown = {clean(k): v for k, v in th0.items() if not is_var(v) and _re.sub(r"_\d+$", "", k) in
                 {_re.sub(r"_\d+$", "", x) for x in _vars(rule)}}
        node["attempts"].append({"rule": rule, "theta": shown, "children": kids, "failed": failed})
    return node


def _first(it):
    for x in it:
        yield x
        return


def _vars(rule):
    out = set()
    def walk(t):
        if is_var(t): out.add(t)
        elif isinstance(t, tuple):
            for i in t: walk(i)
    walk(rule.head)
    for b in rule.body: walk(b)
    return out


def tree_lines(node, indent=0, md=False) -> List[str]:
    """Readable text version of a proof tree."""
    pad = "  " * indent
    mark = "YES" if node["status"] == "YES" else "NO"
    g = fmt(node["goal"])
    out = []
    if node["by"] == "fact":
        out.append(f"{pad}- fact **{g}** is known ({mark})" if md else f"{pad}{g}  <- known fact [{mark}]")
    elif node["by"] == "builtin":
        out.append(f"{pad}- test {g} ({mark})" if md else f"{pad}{g} [{mark}]")
    elif node["by"] == "rule":
        r = node["rule"]
        th = ", ".join(f"{k}/{v}" for k, v in node["theta"].items())
        head = f"{pad}- **{g}** by **{r.name}** ({r.description}) {{{th}}}" if md else \
               f"{pad}{g}  <- by {r.name} {{{th}}}"
        out.append(head)
        for c in node["children"]:
            out += tree_lines(c, indent + 1, md)
    else:
        out.append(f"{pad}- **{g}** cannot be proved ({mark})" if md else f"{pad}{g} [NO: no fact/rule proves it]")
        for a in node["attempts"]:
            th = ", ".join(f"{k}/{v}" for k, v in a["theta"].items())
            out.append(f"{pad}  " + (f"- tried **{a['rule'].name}** {{{th}}}" if md else f"tried {a['rule'].name} {{{th}}}"))
            for c in a["children"]:
                out += tree_lines(c, indent + 2, md)
    return out
