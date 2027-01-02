"""Wang pairing controls, reusing only the corresponding training fold transform."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch

from core import data
from core.loss import score, within
from core.model import build
from core.predict import load
from core.preprocess import encode_bcr, project
from core.train import train_arm
from .geo import require
from .run import SEEDS, tasks


def permutation(row, strata, rng):
    x, m, b = row
    index = np.arange(len(m))
    for group in range(4):
        members = np.flatnonzero((m[:, 0] == 1) & (strata == group))
        if len(members) > 1:
            order = rng.permutation(members)
            index[order] = np.roll(order, 1)
    return x, m, b[index]


def broadcast(row):
    x, m, b = row
    used = m[:, 0] == 1
    z = np.zeros_like(b)
    if used.any():
        z[used] = b[used].mean(0, dtype="d")
    return x, m, z


def inputs(root, donor, ck):
    x, (_, names), bcr = data.sample(root, donor, 0, ck["panel"], receptor=True)
    markers = [list(names).index(k) for k in ("CD38", "SLAMF7")]
    with np.load(root/donor/"d0.npz", allow_pickle=False) as f:
        umi = np.add.reduceat(f["data"].astype("i8"), f["indptr"][:-1])
    signal = x[:, markers].sum(axis=1).A1
    row = (project(x, ck["transform"]), *encode_bcr(bcr, ck["context"]))
    return row, np.column_stack((signal, umi))


def group(signal, cuts):
    return 2*(signal[:, 0] > cuts[0]).astype(int) + (signal[:, 1] > cuts[1])


def infer(info, row, seed, device):
    net = build("table", info["dim"], seed)
    net.load_state_dict(info["state"])
    net.to(device).eval()
    with torch.inference_mode():
        return net(*[torch.as_tensor(x, device=device) for x in row]).cpu().numpy()


def one(work, index, device):
    cohort, folds, _ = tasks(work, "development")
    require(cohort == "wang" and 0 <= index < len(folds), "Expected a Wang fold")
    folder = work/"development"/f"fold_{index:02}"
    spec = folds[index]
    require(spec == json.loads((folder/"fold.json").read_bytes()), "Inconsistent split")
    train, (held,) = data.split(folder/"fold.json")
    root = work/"counts"
    predictions = {}
    for seed in SEEDS:
        ck = load(folder/f"seed_{seed}.pt", held)
        require(ck["seed"] == seed and ck["epochs"] == 20, "Training configuration mismatch")
        f = ck["transform"]
        rows, signals = zip(*(inputs(root, d, ck) for d in train))
        cuts = np.median(np.concatenate(signals), axis=0)
        strata = [group(signal, cuts) for signal in signals]
        goals = []
        for d in train:
            y = project(data.sample(root, d, 7, ck["panel"])[0], f)
            y = torch.as_tensor(y, dtype=torch.float64, device=device)
            goals.append((y, within(y)))

        def shuffled(row, epoch, i):
            rng = np.random.default_rng(np.random.SeedSequence([seed, epoch, i]))
            return permutation(row, strata[i], rng)

        info = train_arm("table", rows, goals, f["scale"], seed, 20, device, augment=shuffled)
        mean = train_arm("table", list(map(broadcast, rows)), goals, f["scale"], seed, 20, device)
        test, signal = inputs(root, held, ck)
        test_groups = group(signal, cuts)
        rng = np.random.default_rng(42)
        full = ck["networks"]["table"]
        predictions[seed] = dict(
            table=[infer(full, test, seed, device)],
            retrain=[infer(info, test, seed, device)],
            broadcast=[infer(mean, broadcast(test), seed, device)],
            paired=[infer(full, permutation(test, test_groups, rng), seed, device) for _ in range(20)],
        )
    # Test labels are used only after all forecasts are materialized.
    target = project(data.sample(root, held, 7, ck["panel"])[0], f)
    stats = []
    for seed, values in predictions.items():
        scores = {k: float(np.mean([score(x, target, f["scale"], device) for x in points]))
                  for k, points in values.items()}
        stats.append(dict(seed=seed, **{k: scores[k]-scores["table"]
                                      for k in ("paired", "retrain", "broadcast")}))
    with (folder/"controls.json").open("x", encoding="utf-8") as out:
        json.dump(stats, out, allow_nan=False)
    print("Pairing controls complete", index, flush=True)


def summary(work, verify=False):
    rows = [json.loads((work/"development"/f"fold_{i:02}"/"controls.json").read_bytes())
            for i in range(6)]
    require(all([r["seed"] for r in fold] == list(SEEDS) for fold in rows), "Incomplete controls")
    if verify:
        path = Path(__file__).resolve().parents[1]/"immunostate"/"replay"/"evidence.json"
        ref = json.loads(path.read_bytes())["wang"]
    for i, seed in enumerate(SEEDS):
        effects = {k: float(np.mean([fold[i][k] for fold in rows]))
                   for k in ("paired", "retrain", "broadcast")}
        print(seed, effects)
        if verify:
            for k, delta in effects.items():
                require(np.isclose(delta, ref[k][i]["mean"], atol=1e-8, rtol=0),
                        f"Control differs: {seed}, {k}")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    cli.add_argument("--folds", nargs="+", type=int)
    cli.add_argument("--verify", action="store_true")
    cli.add_argument("--summary", action="store_true")
    args = cli.parse_args()
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    if not args.summary:
        for i in (args.folds or range(6)):
            one(args.work, i, args.device)
    if args.summary or not args.folds:
        summary(args.work, args.verify)
