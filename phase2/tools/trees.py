"""Graphviz renderers for the three proof trees used in the report."""
import subprocess
from engine.engine import (proof_tree, forward_chain, fmt, subst, Rule, BUILTINS, clean)
from tools.resolution import build_cnf, refute, derivation, clause_str, _consts


def _dot(src, path):
    open(path.replace(".png", ".dot"), "w").write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=220", path.replace(".png", ".dot"), "-o", path], check=True)


def _esc(s):
    return str(s).replace('"', "'")


def backward_png(goal, facts, rules, path):
    tree = proof_tree(goal, facts, rules)
    lines = ["digraph G{rankdir=TB;node[shape=box,fontname=Helvetica,fontsize=11,style=filled];edge[fontname=Helvetica,fontsize=9];"]
    n = [0]

    def new(label, ok):
        n[0] += 1
        col = "#d8f3dc" if ok else "#ffd6d6"
        lines.append(f'n{n[0]}[label="{_esc(label)}",fillcolor="{col}"];')
        return n[0]

    def walk(node, parent=None, elabel=""):
        ok = node["status"] == "YES"
        tag = {"fact": "fact: YES", "builtin": "test", None: ""}.get(node["by"], "")
        me = new(f"{fmt(node['goal'])}\\n{('YES' if ok else 'NO') if node['by'] != 'rule' else 'YES'}"
                 + (f" ({tag})" if node["by"] == "fact" else ""), ok)
        if parent:
            lines.append(f'n{parent}->n{me}[label="{_esc(elabel)}"];')
        if node["by"] == "rule":
            r = node["rule"]
            th = ", ".join(f"{k}/{v}" for k, v in node["theta"].items())
            for c in node["children"]:
                walk(c, me, f"{r.name} {{{th}}}")
        else:
            for a in node["attempts"]:
                th = ", ".join(f"{k}/{v}" for k, v in a["theta"].items())
                for c in a["children"]:
                    walk(c, me, f"try {a['rule'].name} {{{th}}}")
    walk(tree)
    lines.append("}")
    _dot("\n".join(lines), path)
    return tree


def forward_png(goal, facts, rules, path, constants, extra_preds=()):
    trace = []
    known = forward_chain(facts, rules, None, trace)
    prem = {}
    for t in trace:
        body = [subst(t["theta"], b) for b in t["rule"].body if b[0] not in BUILTINS]
        prem[t["derived"]] = (t["level"], t["rule"], t["theta"], body)
    reach = {goal[0]} | set(extra_preds)
    changed = True
    while changed:
        changed = False
        for r in rules:
            if r.head[0] in reach:
                for b in r.body:
                    if b[0] not in reach and b[0] not in BUILTINS:
                        reach.add(b[0]); changed = True
    derived_ok = goal in prem
    if derived_ok:
        keep, stack = set(), [goal]
        while stack:
            g = stack.pop()
            if g in keep: continue
            keep.add(g)
            if g in prem: stack += prem[g][3]
    else:
        keep = {g for g, (lv, r, th, b) in prem.items()
                if g[0] in reach and set(x for x in g[1:]) <= set(constants)}
        # include the facts they use
        for g in list(keep):
            keep |= {b for b in prem[g][3]}
    lines = ["digraph G{rankdir=BT;node[fontname=Helvetica,fontsize=11];edge[fontname=Helvetica,fontsize=9];"]
    ids, levels = {}, {}
    for g in keep:
        ids[g] = f"f{len(ids)}"
        lv = prem[g][0] if g in prem else 0
        levels.setdefault(lv, []).append(g)
        col = "#d8f3dc" if g == goal else ("#e8f0fe" if g in prem else "#fff3bf")
        lines.append(f'{ids[g]}[shape=box,style=filled,fillcolor="{col}",label="{_esc(fmt(g))}"];')
    rc = 0
    for g in keep:
        if g in prem:
            lv, r, th, body = prem[g]
            rc += 1
            sub = ", ".join(f"{clean(k)}/{v}" for k, v in th.items())
            lines.append(f'r{rc}[shape=ellipse,label="{r.name}\\n{{{_esc(sub)}}}\\nstep {lv}"];')
            for b in body:
                if b in ids:
                    lines.append(f"{ids[b]}->r{rc};")
            lines.append(f"r{rc}->{ids[g]};")
    for lv, gs in levels.items():
        lines.append("{rank=same;" + ";".join(ids[g] for g in gs) + ";}")
    if not derived_ok:
        lines.append(f'goalx[shape=box,style="dashed,filled",fillcolor="#ffd6d6",label="{_esc(fmt(goal))}\\nNEVER DERIVED (NO)"];')
    lines.append("}")
    _dot("\n".join(lines), path)
    return {"derived": derived_ok, "levels": {lv: [fmt(g) for g in gs] for lv, gs in levels.items()}}


def resolution_png(goal, facts, rules, path, constants):
    tree = proof_tree(goal, facts, rules)
    clauses, labels = build_cnf(goal, facts, rules, constants, tree)
    proved, allc, steps = refute(clauses)
    out = {"clauses": [(f"C{i+1}", clause_str(c), labels[i]) for i, c in enumerate(clauses)],
           "proved": proved, "steps": [], "total": len(allc)}
    lines = ["digraph G{rankdir=TB;node[shape=box,fontname=Helvetica,fontsize=10,style=filled,fillcolor=white];edge[fontname=Helvetica,fontsize=9];"]
    if proved:
        need = derivation(allc, steps)
        by_new = {k: (i, j, a) for k, i, j, a in steps}
        name, sn = {}, 0
        for k in need:
            if k < len(clauses):
                name[k] = f"C{k+1}"
            else:
                sn += 1
                name[k] = f"S{sn}"
        for k in need:
            col = "#d8f3dc" if not allc[k] else ("#ffe8cc" if k == len(clauses) - 1 else "#e8eaff")
            lines.append(f'c{k}[label="{name[k]}: {_esc(clause_str(allc[k]))}",fillcolor="{col}"];')
            if k in by_new:
                i, j, a = by_new[k]
                lines.append(f'c{i}->c{k}[label="{_esc(fmt(a))}"];c{j}->c{k};')
                out["steps"].append((name[k], name[i], name[j], fmt(a), clause_str(allc[k])))
    else:
        lines.append('x[label="No further resolvents can be produced:\\nempty clause NOT derivable\\n=> query is NOT proved (NO)",fillcolor="#ffd6d6"];')
        for k in range(len(clauses), len(allc)):
            pass
        shown = [k for k in range(len(clauses) - 1, len(allc))]
        for k in shown:
            lines.append(f'c{k}[label="{("C%d" % (k+1)) if k < len(clauses) else ("S%d" % (k-len(clauses)+1))}: {_esc(clause_str(allc[k]))}"];')
        for k, i, j, a in steps:
            lines.append(f'c{i}->c{k}[label="{_esc(fmt(a))}"];' + (f"c{j}->c{k};" if j in shown else ""))
            out["steps"].append((f"S{k-len(clauses)+1}", f"{'C%d'%(i+1) if i<len(clauses) else 'S%d'%(i-len(clauses)+1)}",
                                 f"{'C%d'%(j+1) if j<len(clauses) else 'S%d'%(j-len(clauses)+1)}", fmt(a), clause_str(allc[k])))
        lines.append(f"c{len(clauses)-1}->x[style=dotted];")
    lines.append("}")
    _dot("\n".join(lines), path)
    return out
