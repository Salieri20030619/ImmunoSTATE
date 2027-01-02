"""Compute donor-equal statistics from newly generated predictions."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

from .geo import require
from .run import tasks


def compare(model, reference):
    m, r = map(np.asarray, (model, reference))
    require(r.ndim == 1 and m.shape == r.shape and len(m) > 0 and
            np.isfinite(m).all() and np.isfinite(r).all() and r.mean() > 0,
            "Invalid paired scores")
    delta = r - m
    p = None
    if (delta != 0).all() and len(set(abs(delta))) == len(delta):
        p = float(wilcoxon(delta, alternative="two-sided", method="exact").pvalue)
    return dict(n=len(m), model_V=float(m.mean()), reference_V=float(r.mean()),
                reduction_pct=float(100*(1-m.mean()/r.mean())),
                wins=int((delta > 0).sum()), median_delta=float(np.median(delta)),
                paired_p=p)


def collect(work, stage):
    cohort, folds, seeds = tasks(work, stage)
    expected = {"holdout": (1, 12), "sound": (20, 53), "wang": (6, 6)}
    nfold, n = expected["holdout" if stage == "holdout" else cohort]
    require(len(folds) == nfold, "Wrong fold count")
    values = {s: {} for s in seeds}
    required = ({"rna", "mask", "table", "ridge_rna", "ridge_mask", "ridge_table", "copy"}
                if cohort == "wang" else {"RI", "RO", "F", "OR", "ridge", "copyR"})
    for i, spec in enumerate(folds):
        d = work/stage/f"fold_{i:02}"
        require(json.loads((d/"fold.json").read_bytes()) == spec, "Split mismatch")
        rows = json.loads((d/"scores.json").read_bytes())
        for row in rows:
            key, seed = row["donor"], row["seed"]
            require(row["fold"] == i and key in spec["test"] and seed in seeds
                    and key not in values[seed], "Invalid or duplicated test result")
            require(required == set(row["scores"]) and all(
                np.isfinite(v) and v >= -1e-9 for v in row["scores"].values()), "Invalid model scores")
            values[seed][key] = row["scores"]
    expected_keys = [k for spec in folds for k in spec["test"]]
    require(len(expected_keys) == len(set(expected_keys)) == n and
            all(set(x) == set(expected_keys) for x in values.values()), "Missing donor or seed")
    return cohort, values


def report(work, stage):
    cohort, values = collect(work, stage)
    spec = json.loads((work/"study.json").read_bytes())
    keys = sorted(next(iter(values.values())))
    groups = {"all": keys}
    if cohort == "sound":
        groups.update(same=[k for k in keys if k in spec["same"]],
                      cross=[k for k in keys if k not in spec["same"]])
        pairs = [("RI", "RO"), ("RI", "ridge"), ("RI", "copyR"),
                 ("F", "RO"), ("F", "RI"), ("F", "ridge"), ("ridge", "RO"), ("copyR", "RO")]
    else:
        pairs = [("mask", "rna"), ("table", "mask"), ("table", "rna"),
                 ("ridge_table", "ridge_mask")]
    output = []
    for group, subjects in groups.items():
        require(subjects, "Empty group")
        for method, baseline in pairs:
            def scores(arm):
                return np.array([[d[k][arm] for k in subjects] for d in values.values()])
            x, y = scores(method), scores(baseline)
            header = dict(group=group, method=method, baseline=baseline)
            per_seed = []
            for seed, a, b in zip(values, x, y):
                result = compare(a, b)
                per_seed.append(result["reduction_pct"])
                output.append(dict(**header, seed=seed, **result))
            if len(per_seed) > 1:
                # Pairs below are donors after averaging seeds. The slide effect
                # size is the arithmetic mean of seed-specific percentage changes.
                output.append(dict(**header, seed="mean", **compare(x.mean(0), y.mean(0)),
                                   mean_seed_pct=float(np.mean(per_seed)),
                                   sd_seed_pp=float(np.std(per_seed, ddof=1)),
                                   wins_all_seeds=int(np.all(x < y, axis=0).sum())))
    return output


def verify(rows, cohort, stage):
    """Check the displayed precision only after scoring. Never used for fitting."""
    evidence = Path(__file__).resolve().parents[1]/"immunostate"/"replay"/"evidence.json"
    ref = json.loads(evidence.read_bytes())
    if cohort == "wang":
        targets = {("all", "mask", "rna"): "STmask", ("all", "table", "mask"): "STcontent",
                   ("all", "table", "rna"): "STtotal"}
    elif stage == "holdout":
        targets = {("all", "RI", "RO"): "secondary", ("all", "F", "RO"): "primary"}
    else:
        targets = {(g, "RI", base): key for g in ("all", "same", "cross")
                   for base, key in (("RO", "RO"), ("ridge", "Rridge"), ("copyR", "Rcopy"))}
    mismatches = []
    for (group, arm, base), key in targets.items():
        actual = [r for r in rows if (r["group"], r["method"], r["baseline"]) == (group, arm, base)]
        if stage == "holdout":
            old = [ref["hold"][key]]
        else:
            section = "wang" if cohort == "wang" else ("sl" if group == "all" else group)
            old = ref[section][key]
        require(len(actual) == len(old) + int(len(old) > 1), "Incomplete comparison")
        for new, expected in zip(actual, old):
            if (round(new["reduction_pct"], 2) != round(expected["rel"], 2)
                    or new["wins"] != expected["wins"] or new["n"] != expected["n"]):
                mismatches.append((group, arm, base, new["seed"]))
        if len(old) > 1 and round(actual[-1]["mean_seed_pct"], 2) != round(
                float(np.mean([r["rel"] for r in old])), 2):
            mismatches.append((group, arm, base, "mean"))
    if stage == "holdout":
        copy, = [r for r in rows if r["group"] == "all" and r["method"] == "copyR"]
        if round(copy["model_V"], 6) != ref["hold"]["vals"][-1]:
            mismatches.append(("all", "copyR", "mean V", 42))
    if mismatches:
        raise ValueError(f"Differences at slide precision: {mismatches}")
    print("Matched reference percentages and donor wins:", len(targets), "comparisons")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--stage", choices=("development", "holdout"), default="development")
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    rows = report(args.work, args.stage)
    path = args.work/args.stage/"summary.csv"
    with path.open("w", encoding="utf-8", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(path)
    for r in rows:
        if r["seed"] == "mean" or args.stage == "holdout":
            print(r["group"], r["method"], "vs", r["baseline"],
                  f'{r.get("mean_seed_pct", r["reduction_pct"]):+.2f}%')
    if args.verify:
        verify(rows, tasks(args.work, args.stage)[0], args.stage)
