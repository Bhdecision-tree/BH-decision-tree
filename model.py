"""BlueHealer hospital targeting model.

Which type of hospital should the sales team approach first?

This one file is used two ways:

1. By the website. index.html loads this file and runs it in the browser
   (through Pyodide), so every number on the site comes from the functions below.
2. On its own. Run `python model.py` to print the full analysis in a terminal.
   Add `--n 25` to change how many hospitals the campaign simulation approaches.

All money is in thousands of dollars ($K). Costs and losses are entered as
positive numbers.
"""

import json
import random
import sys

# The team's estimates for each hospital type.
#   adopt  : chance (%) the hospital adopts after the sales effort
#   sunk   : sales and travel cost lost if it does not adopt
#   pp, pb : chance (%) an adopting hospital is profitable / breaks even
#            (the chance it loses money is whatever is left of 100%)
#   profit : net profit when profitable
#   loss   : net loss when not profitable
DEFAULTS = [
    {"name": "Urban Academic",  "adopt": 40, "sunk": 20, "pp": 60, "pb": 25, "profit": 90, "loss": 40},
    {"name": "Urban Community", "adopt": 50, "sunk": 10, "pp": 30, "pb": 40, "profit": 60, "loss": 40},
    {"name": "Rural Referral",  "adopt": 55, "sunk": 15, "pp": 40, "pb": 30, "profit": 75, "loss": 50},
    {"name": "Critical Access", "adopt": 60, "sunk": 15, "pp": 50, "pb": 30, "profit": 78, "loss": 52},
]

TRIALS = 5000      # simulated campaigns per hospital type
SEED = 12345       # fixed seed, so the same inputs always give the same simulation

# For each decision method: which figure it looks at, and whether bigger is better.
CRITERIA = {
    "emv":     ("emv",    True),    # risk neutral: highest expected value
    "maximax": ("best",   True),    # optimist: highest best case
    "maximin": ("worst",  True),    # cautious: least bad worst case
    "regret":  ("regret", False),   # minimax regret: smallest largest regret
}


def analyse_type(t):
    """Solve one branch of the decision tree from right to left."""
    pa = t["adopt"] / 100
    pp = t["pp"] / 100
    pb = t["pb"] / 100
    pn = max(0.0, 1 - pp - pb)

    # Stage 2: expected value if the hospital adopts.
    ev2 = pp * t["profit"] - pn * t["loss"]
    # Stage 1: weigh that against the sales cost lost when it does not adopt.
    emv = pa * ev2 - (1 - pa) * t["sunk"]

    # The four ways one approach can end: (chance, payoff).
    ends = [
        (pa * pp, t["profit"]),
        (pa * pb, 0),
        (pa * pn, -t["loss"]),
        (1 - pa, -t["sunk"]),
    ]
    possible = [payoff for chance, payoff in ends if chance > 1e-9]

    p_loss = (1 - pa) * (1 if t["sunk"] > 0 else 0) + pa * pn * (1 if t["loss"] > 0 else 0)
    denom = ev2 + t["sunk"]

    return {
        "pa": pa, "pp": pp, "pb": pb, "pn": pn,
        "ev2": ev2,
        "emv": emv,
        "best": max(possible),                       # used by maximax
        "worst": min(possible),                      # used by maximin
        "states": [payoff for _, payoff in ends],    # profitable, break-even, loss, no adoption
        "pLoss": p_loss,                             # chance one approach loses money
        "breakeven": t["sunk"] / denom if denom > 0 else None,   # adoption rate where EMV = 0
    }


def analyse(types):
    """Analyse every hospital type and rank them under each decision method."""
    res = [analyse_type(t) for t in types]

    # Regret: in each outcome, how far a type falls short of the best type for that outcome.
    col_max = [max(r["states"][s] for r in res) for s in range(4)]
    for r in res:
        r["regrets"] = [col_max[s] - r["states"][s] for s in range(4)]
        r["regret"] = max(r["regrets"])

    rank = {}
    for name, (field, higher_is_better) in CRITERIA.items():
        sign = 1 if higher_is_better else -1
        # Best first. Ties go to the higher EMV.
        rank[name] = sorted(range(len(res)), key=lambda i: (-sign * res[i][field], -res[i]["emv"]))

    return {"res": res, "rank": rank}


def simulate(types, n, trials=TRIALS, seed=SEED):
    """Monte Carlo: play out `trials` campaigns of `n` hospital approaches per type."""
    out = []
    for i, t in enumerate(types):
        r = analyse_type(t)
        payoffs = r["states"]
        weights = [r["pa"] * r["pp"], r["pa"] * r["pb"], r["pa"] * r["pn"], 1 - r["pa"]]
        rng = random.Random(seed + i)
        totals = sorted(sum(rng.choices(payoffs, weights=weights, k=n)) for _ in range(trials))
        out.append({
            "all": totals,
            "pLoss": sum(1 for x in totals if x < -1e-9) / trials,   # chance the campaign loses money
            "p5": totals[int(trials * 0.05)],                         # 9 in 10 campaigns land
            "p95": totals[int(trials * 0.95)],                        # between p5 and p95
        })
    return out


# ---- thin wrappers the website calls (text in, text out) ----

def analyse_json(types_json):
    return json.dumps(analyse(json.loads(types_json)))


def simulate_json(types_json, n):
    return json.dumps(simulate(json.loads(types_json), int(n)))


# ---- command-line report ----

def money(v, digits=2):
    if abs(v) < 0.5 * 10 ** -digits:
        return "$%.*fK" % (digits, 0)
    return "%s$%.*fK" % ("-" if v < 0 else "+", digits, abs(v))


def report(types=DEFAULTS, n=10):
    out = analyse(types)
    res, rank = out["res"], out["rank"]

    print("BlueHealer hospital targeting model")
    print("=" * 78)
    print("%-18s %14s %10s %10s %11s %11s" % ("Hospital type", "If adopted", "EMV", "Best", "Worst", "Max regret"))
    for i in rank["emv"]:
        r = res[i]
        print("%-18s %14s %10s %10s %11s %11s" % (
            types[i]["name"], money(r["ev2"], 1), money(r["emv"]),
            money(r["best"], 0), money(r["worst"], 0), "$%.0fK" % r["regret"]))

    print()
    print("Recommended first target under each decision method")
    labels = {"emv": "Risk neutral (EMV)", "maximax": "Maximax", "maximin": "Maximin", "regret": "Minimax regret"}
    for key, label in labels.items():
        print("  %-20s %s" % (label, types[rank[key][0]]["name"]))

    print()
    print("Campaign of %d hospitals, %d simulated campaigns per type" % (n, TRIALS))
    print("%-18s %16s %16s %24s" % ("Hospital type", "Expected total", "Chance of loss", "9-in-10 range"))
    sims = simulate(types, n)
    for i in rank["emv"]:
        s = sims[i]
        print("%-18s %16s %15.0f%% %24s" % (
            types[i]["name"], money(res[i]["emv"] * n, 1), s["pLoss"] * 100,
            "%s to %s" % (money(s["p5"], 0), money(s["p95"], 0))))


if __name__ == "__main__":
    campaign = 10
    if "--n" in sys.argv:
        campaign = int(sys.argv[sys.argv.index("--n") + 1])
    report(DEFAULTS, campaign)
