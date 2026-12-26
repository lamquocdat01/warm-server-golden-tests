"""Recompute the results of RQ1, RQ2 and RQ3 from the raw records in data/ and compare them with the numbers printed in the paper.

    python reproduce.py            (needs Python 3.10+ and numpy; about one minute)

This is a second implementation, written after the study. It does not import anything from code/. The bootstrap uses the seed and the
resampling scheme of the analysis plan, so that the intervals can be compared digit by digit. No language model is called.
"""
import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parent
COLD, SAME, SHUF, INTER = ["L1", "L2", "L3"], ["WA1", "WA2", "WA3"], ["WB1", "WB2", "WB3"], ["I1", "I2", "I3"]
STAGES = ("route", "generate")
VERSIONS = ["0.30.7", "0.30.10", "0.40.22", "0.40.23"]
OUT: dict[str, str] = {}


def rows(name):
    p = ROOT / "data" / name
    with (gzip.open(p, "rt", encoding="utf-8") if p.suffix == ".gz" else open(p, encoding="utf-8")) as f:
        return [json.loads(line) for line in f]


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def interval(c):
    return f"[{pct(c[0])}, {pct(c[1])}]"


def bootstrap(matrix, statistic, level=0.95):
    """Percentile interval; one row of the matrix per question."""
    rng, n = np.random.default_rng(20261220), len(matrix)
    values = np.array([statistic(matrix[rng.integers(0, n, n)]) for _ in range(10000)])
    return np.quantile(values, [(1 - level) / 2, (1 + level) / 2])


blocks = rows("blocks.jsonl")
done = {}
for b in blocks:
    if b["status"] == "ok":
        done.setdefault(b["block"], b["attempt"])
answers = defaultdict(dict)
for r in rows("answers.jsonl.gz"):
    if r["stage"] != "interleaved" and done.get(r["block"]) == r["attempt"]:
        answers[r["block"], r["run"]][r["qid"], r["stage"]] = r
questions = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))


def differs(ref, run, field="text"):
    """Questions x 1 vector: number of the two tests of a question that differ from the reference run."""
    def one(q, s):
        a, b = ref.get((q, s)), run.get((q, s))
        return not (a and b and a["ok"] and b["ok"] and a[field] == b[field])
    return lambda qs: np.array([sum(one(q, s) for s in STAGES) for q in qs], float)


def table(runs, ref, names, qs, field="text"):
    return np.column_stack([differs(runs[ref], runs[n], field)(qs) for n in names])


# ---------------------------------------------------------------- RQ1
pairs = {"QO": ("qwen", "E1"), "QL": ("qwen", "E2"), "LO": ("llama", "E1"), "LL": ("llama", "E2"), "Ph": ("phi4", "E1")}
rate = lambda m: m.mean() / 2  # noqa: E731
p_raw, low, fa_all, int_ci = {}, {}, {}, {}
for key, (model, engine) in pairs.items():
    runs = {run: a for (block, run), a in answers.items() if block.startswith(f"RQ1|{model}|{engine}|")}
    qs = questions["q120"]
    cold, same, shuf = (table(runs, "G", n, qs) for n in (COLD, SAME, SHUF))
    warm = np.hstack([same, shuf])
    assert cold.sum() == 0, "a cold run differs from the golden run"
    diff = lambda m, k=3: rate(m[:, k:]) - rate(m[:, :k])  # noqa: E731
    ci = bootstrap(np.hstack([cold, warm]), diff)
    fa_all[key], low[key] = rate(warm), ci[0]
    d = warm.mean(axis=1) - cold.mean(axis=1)
    pos, neg = int((d > 0).sum()), int((d < 0).sum())
    p_raw[key] = sum(math.comb(pos + neg, i) for i in range(pos, pos + neg + 1)) / 2 ** (pos + neg)
    OUT[key + "Fa"], OUT[key + "Ci"], OUT[key + "Pos"] = pct(rate(warm)), interval(ci), str(pos)
    OUT[key + "H"] = f"{2 * math.asin(math.sqrt(rate(warm))):.2f}"
    OUT[key + "Wa"], OUT[key + "Wb"], OUT[key + "Vict"] = pct(rate(same)), pct(rate(shuf)), str(sum(any(runs[n][i]["text"] != runs["G"][i]["text"] for n in SAME + SHUF) for i in runs["G"]))
    labels = np.hstack([table(runs, "G", n, qs, "label") for n in (COLD, SAME, SHUF)])
    OUT[key + "Lab"] = pct(rate(labels[:, 3:]))
    inter = table(runs, "G", INTER, qs)
    ci90 = bootstrap(np.hstack([same, inter]), diff, 0.90)
    if key == "Ph":
        OUT["PhInt"], OUT["PhIntCi"] = pct(rate(inter) - rate(same)), interval(ci90)
        continue
    int_ci[key] = ci90
    OUT[key + "Ord"], OUT[key + "OrdCi"], OUT[key + "LabCi"] = pct(rate(shuf) - rate(same)), interval(bootstrap(np.hstack([same, shuf]), diff)), interval(bootstrap(labels, diff))
    OUT[key + "WaCi"], OUT[key + "WbCi"] = interval(bootstrap(same, rate)), interval(bootstrap(shuf, rate))
    new = np.hstack([table(runs, "G", n, questions["q120_new"]) for n in (COLD, SAME, SHUF)])
    OUT[key + "New"], OUT[key + "NewCi"] = pct(rate(new[:, 3:])), interval(bootstrap(new, diff))
    # cache off: same mode, default golden files, cost
    g, off = ("KG", ["K1", "K2", "K3"]) if engine == "E1" else ("XG", ["X1", "X2", "X3"])
    assert table(runs, g, off, qs).sum() == 0, "a cache-off run differs from its golden run"
    assert table(runs, "WA2", ["WA3"], qs).sum() == 0
    if engine == "E2":
        assert all(runs[n][i]["server_metrics"]["cache_n"] == 0 for n in off for i in runs[n])
    OUT[key + "Def"] = pct(rate(table(runs, "G", [g, *off], qs)))
    seconds = np.array([[sum(runs[n][q, s]["seconds"] for s in STAGES) for n in [*SAME, "G", *COLD, *off]] for q in qs])
    ratio = lambda m: m[:, 7:].sum() / m[:, :3].sum()  # noqa: E731
    OUT[key + "Cost"], OUT[key + "CostCi"] = f"{ratio(seconds):.2f}", "[" + ", ".join(f"{x:.2f}" for x in bootstrap(seconds, ratio)) + "]"
    OUT[key + "CostCold"] = f"{(seconds[:, 7:].sum() / 3) / (seconds[:, 3:7].sum() / 4):.2f}"
    if engine == "E1":
        OUT[key + "Inv"] = pct(rate(table(runs, "G", ["P1", "P2", "P3"], qs)) - rate(same))
    else:  # exploratory: cached tokens
        c = Counter()
        for n in SAME + SHUF + INTER:
            for i, r in runs[n].items():
                c[r["server_metrics"]["cache_n"] == runs["G"][i]["server_metrics"]["cache_n"], r["text"] != runs["G"][i]["text"]] += 1
        OUT[key + "EqN"], OUT[key + "EqK"] = f"{c[True, True] + c[True, False]:,}", str(c[True, True])
        OUT[key + "NeN"], OUT[key + "NeK"] = f"{c[False, True] + c[False, False]:,}", str(c[False, True])
core = ["QO", "QL", "LO", "LL"]
holm, top = {}, 0.0
for i, k in enumerate(sorted(core, key=p_raw.get)):
    top = max(top, min(1.0, (4 - i) * p_raw[k]))
    holm[k] = top
    a, b = f"{top:.1e}".split("e")
    OUT[k + "P"] = f"{a}\\times 10^{{{int(b)}}}"
OUT["NPass"] = str(sum(holm[k] < 0.05 and low[k] >= 0.02 for k in core))
OUT["FaMin"], OUT["FaMax"] = pct(min(fa_all[k] for k in core)), pct(max(fa_all[k] for k in core))
OUT["IntMinLo"], OUT["IntMaxHi"] = pct(min(c[0] for c in int_ci.values())), pct(max(c[1] for c in int_ci.values()))


# ---------------------------------------------------------------- RQ2: classes of the switches
def classify(runs, names, ms):
    reference = median(ms(r) for (q, s), r in runs["C1"].items() if s == "generate")
    t = {n: np.array([ms(r) for (q, s), r in runs[n].items() if s == "generate"]) for n in names}
    if all((v >= 0.5 * reference).mean() >= 0.9 for v in t.values()):
        return "off"
    return "on" if all((v < 0.1 * reference).mean() >= 0.9 for v in t.values()) else "partly"


SWITCH = {"P": ["P1", "P2", "P3"], "S": ["S1", "S2", "S3", "Sd"], "K": ["K1", "K2", "K3"], "R": ["R1", "R2", "R3", "Rd"], "N": ["N1", "N2", "N3", "Nd"]}
found = {}
for v in VERSIONS:
    runs = {run: a for (block, run), a in answers.items() if block.startswith(f"RQ2a|{v}|")}
    for s, names in SWITCH.items():
        found[v, s] = classify(runs, names, lambda r: r["server_metrics"]["prompt_eval_duration"])
    off_by = lambda n: sum(runs[n][i]["text"] != runs["C1"][i]["text"] for i in runs["C1"]) / 40  # noqa: E731,B023
    assert off_by("C2") == 0 and all(off_by(f"P{i}") == off_by(f"W{i}") for i in (1, 2, 3))
    found[v, "warm"], found[v, "twice"] = off_by("W1"), off_by("Nd")
runs = {run: a for (block, run), a in answers.items() if block.startswith("RQ2a|LS")}
found["llama-server", "X"] = classify(runs, ["X1", "X2", "X3", "Xd"], lambda r: r["server_metrics"]["prompt_ms"])
found["llama-server", "CR"] = classify(runs, ["CR1", "CR2", "CR3", "CRd"], lambda r: r["server_metrics"]["prompt_ms"])
EXPECTED = {"P": ["on"] * 4, "S": ["off", "partly", "on", "on"], "K": ["off"] * 4, "R": ["partly"] * 4, "N": ["on"] * 4}
classes_ok = all([found[v, s] for v in VERSIONS] == e for s, e in EXPECTED.items()) and (found["llama-server", "X"], found["llama-server", "CR"]) == ("off", "partly")
OUT["VerOld"], OUT["VerNew"] = pct(found["0.30.7", "warm"]), pct(found["0.40.23", "warm"])
OUT["DblLo"], OUT["DblHi"] = pct(min(found[v, "twice"] for v in VERSIONS)), pct(max(found[v, "twice"] for v in VERSIONS))

# ---------------------------------------------------------------- RQ3: verdicts of project tests
tests = defaultdict(dict)
for r in rows("project_tests.jsonl.gz"):
    tests[r["project"], r["run"]][r["test"]] = r["verdict"]
unusable = defaultdict(set)
for r in rows("project_runs.jsonl"):
    unusable[r["project"]] |= set(r.get("unusable_golden") or [])
compared = json.loads((ROOT / "data" / "text_comparing_tests.json").read_text(encoding="utf-8"))
summary = {}
for project in ("pdl_c", "pdl_s", "gotests", "council", "mall", "rollama"):
    c, w, x, k = (["LS1", "LS2", "LS3"], ["AS1", "AS2", "AS3"], [], []) if project == "pdl_s" else (COLD, ["A1", "A2", "A3"], ["X1", "X2", "X3"], ["K1", "K2", "K3"])
    option = [] if project == "pdl_s" else ["P1", "P2", "P3"]
    names = set(compared[project]) - unusable[project]
    red = {n: {t for t in names if tests[project, n].get(t, "error") in ("failed", "error")} for n in c + w + x + option + k}
    kind = Counter()
    for t in names:
        if any(t in red[n] for n in c):
            kind["cold"] += 1
        elif (all(t in red[n] for n in w) or sum(t in red[n] for n in x) >= 2) and not any(t in red[n] for n in k):
            kind["state"] += 1
        elif any(t in r for r in red.values()):
            kind["other"] += 1
    summary[project] = (len(names), kind["state"], kind["cold"], kind["other"], red, w + x + option, c)
OUT["PdlN"], OUT["PdlDep"], OUT["PdlUns"], OUT["PdlOther"] = (str(v) for v in summary["pdl_c"][:4])
OUT["PdlSDep"], OUT["PdlSUns"] = str(summary["pdl_s"][1]), str(summary["pdl_s"][2])
OUT["PdlSColdRed"] = str(sum(len(summary["pdl_s"][4][n]) for n in summary["pdl_s"][6]))
n_red = [len(summary["pdl_c"][4][n]) for n in summary["pdl_c"][5]]
OUT["PdlWarmLo"], OUT["PdlWarmHi"] = str(min(n_red)), str(max(n_red))
others = {p: summary[p][:4] for p in ("gotests", "council", "mall", "rollama")}
others_ok = others == {"gotests": (5, 0, 0, 1), "council": (1, 0, 0, 0), "mall": (7, 1, 0, 0), "rollama": (2, 0, 0, 0)}

# ---------------------------------------------------------------- comparison with the paper
paper = json.loads((ROOT / "results" / "paper_numbers.json").read_text(encoding="utf-8"))
bad = [(k, v, paper.get(k)) for k, v in OUT.items() if paper.get(k) != v]
for k in core + ["Ph"]:
    print(f"{k}: warm {OUT[k + 'Fa']} % {OUT[k + 'Ci']}; recorded order {OUT[k + 'Wa']} %, shuffled {OUT[k + 'Wb']} %")
print("pairs that meet the threshold of H1:", OUT["NPass"], "of 4")
print("classes of the switches as in the paper:", classes_ok)
print("project suites (tests, state-dependent, red when cold, other red):", {p: v[:4] for p, v in summary.items()})
print(f"{len(OUT) - len(bad)} of {len(OUT)} recomputed numbers equal the paper")
for k, v, w in bad:
    print("DIFFERENT", k, "recomputed", v, "paper", w)
sys.exit(1 if bad or not classes_ok or not others_ok else 0)
