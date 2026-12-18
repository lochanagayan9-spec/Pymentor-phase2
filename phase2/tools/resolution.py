"""Proof by contradiction (resolution) for the report. Rules with variables are first
instantiated over the constants relevant to the query (ground CNF), then the negated
query is added and resolved (set-of-support, breadth first) until the empty clause
appears - or until no new clause can be produced (NO query)."""
import itertools
from engine.engine import Rule, fmt, is_var, subst, BUILTINS


def lit_str(l):
    return ("NOT " if not l[0] else "") + fmt(l[1])


def clause_str(c):
    return " OR ".join(sorted(lit_str(l) for l in c)) if c else "[] (empty clause)"


def _consts(term, out):
    if isinstance(term, tuple):
        for t in term:
            _consts(t, out)
    elif not is_var(term):
        out.add(term)


def _vars(rule):
    out = []
    def walk(t):
        if is_var(t) and t not in out: out.append(t)
        elif isinstance(t, tuple):
            for i in t: walk(i)
    walk(rule.head)
    for b in rule.body: walk(b)
    return out


def _instances(node, acc):
    """Collect (rule, theta) pairs the backward proof used or tried."""
    if node["by"] == "rule":
        acc.append((node["rule"], dict(node["theta"])))
    for a in ([] if node["by"] == "rule" else node.get("attempts", [])):
        acc.append((a["rule"], dict(a["theta"])))
        for c in a["children"]:
            _instances(c, acc)
    for c in node["children"]:
        _instances(c, acc)


def build_cnf(goal, facts, rules, constants, tree):
    """Ground CNF = the rule instances the backward proof used/tried (unbound variables are
    instantiated over `constants`) + the facts they mention + the negated goal."""
    raw = []
    _instances(tree, raw)
    insts, seen = [], set()
    for r, th in raw:
        free = [v for v in _vars(r) if v not in th or is_var(th[v])]
        for combo in itertools.product(sorted(constants, key=str), repeat=len(free)):
            t2 = {k: v for k, v in th.items() if not is_var(v)}
            t2.update(dict(zip(free, combo)))
            key = (r.name, tuple(sorted(t2.items(), key=str)))
            if key in seen:
                continue
            seen.add(key)
            insts.append((r, t2, subst(t2, r.head), [subst(t2, b) for b in r.body]))
    clauses, labels, atoms = [], [], set()
    for r, th, head, body in insts:
        if any(b[0] in BUILTINS for b in body):
            continue
        clauses.append(frozenset([(False, b) for b in body] + [(True, head)]))
        labels.append(f"{r.name} {{{', '.join(f'{k}/{v}' for k, v in th.items())}}}")
        atoms |= set(body)
    for f in facts:
        if f in atoms:
            clauses.append(frozenset([(True, f)]))
            labels.append("fact")
    clauses.append(frozenset([(False, goal)]))
    labels.append("negated query")
    return clauses, labels


def resolve(c1, c2):
    out = []
    for l in c1:
        comp = (not l[0], l[1])
        if comp in c2:
            res = (c1 - {l}) | (c2 - {comp})
            if any((not s, a) in res for s, a in res):      # tautology
                continue
            out.append((frozenset(res), l[1]))
    return out


def refute(clauses, max_steps=5000):
    """Set-of-support resolution. Returns (proved?, all_clauses, steps) where
    steps = [(new_index, i, j, atom)] and new clauses are appended to all_clauses."""
    allc = list(clauses)
    seen = {c: k for k, c in enumerate(allc)}
    steps = []
    sos = [len(allc) - 1]                          # negated query
    qi = 0
    while qi < len(sos) and len(allc) < max_steps:
        i = sos[qi]; qi += 1
        for j in range(len(allc)):
            if j == i:
                continue
            for res, atom in resolve(allc[i], allc[j]):
                if res in seen:
                    continue
                allc.append(res); k = len(allc) - 1
                seen[res] = k; steps.append((k, i, j, atom)); sos.append(k)
                if not res:
                    return True, allc, steps
    return False, allc, steps


def derivation(allc, steps):
    """Ancestors of the empty clause, in order, with display numbers."""
    by_new = {k: (i, j, a) for k, i, j, a in steps}
    empty = next((k for k, c in enumerate(allc) if not c), None)
    if empty is None:
        return []
    need, stack = set(), [empty]
    while stack:
        k = stack.pop()
        if k in need: continue
        need.add(k)
        if k in by_new:
            stack += [by_new[k][0], by_new[k][1]]
    return sorted(need)
