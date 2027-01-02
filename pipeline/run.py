"""Train, predict, and score one or more locked splits without tuning."""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import torch

from core import data
from core.loss import score
from core.predict import load, predict
from core.preprocess import project
from core.train import fit_many
from .geo import require

SEEDS = (42, 123, 2026)


def tasks(work, stage):
    config = json.loads((work/"study.json").read_bytes())
    cohort = config["cohort"]
    if stage == "holdout":
        require(cohort == "sound", "Holdout applies only to Sound Life")
        return cohort, [config["holdout"]], (42,)
    require(stage == "development", "Unknown study stage")
    return cohort, config["folds"], SEEDS


def one(work, stage, index, device):
    cohort, folds, seeds = tasks(work, stage)
    require(0 <= index < len(folds), "Invalid fold")
    spec = folds[index]
    dest = work/stage/f"fold_{index:02}"
    dest.mkdir(parents=True, exist_ok=False)
    split = dest/"fold.json"
    split.write_text(json.dumps(spec), encoding="utf-8")
    _, test = data.split(split)
    runs = [(s, dest/f"seed_{s}.pt") for s in seeds]
    counts = work/"counts"
    fit_many(cohort, counts, split, runs, epochs=20, device=device, main_only=True)
    # Freeze every prediction before opening any test outcome for this fold.
    for seed, checkpoint in runs:
        for donor in test:
            values = predict(checkpoint, counts, donor, device)
            with (dest/f"{seed}_{donor}.npz").open("xb") as f:
                np.savez(f, **values)
    rows = []
    for seed, checkpoint in runs:
        ck = load(checkpoint, test[0])
        for donor in test:
            x, _, _ = data.sample(counts, donor, ck["day"], ck["panel"])
            y = project(x, ck["transform"])
            with np.load(dest/f"{seed}_{donor}.npz", allow_pickle=False) as clouds:
                errors = {key: score(clouds[key], y, ck["transform"]["scale"], device)
                          for key in clouds.files}
            rows.append(dict(donor=donor, fold=index, seed=seed, scores=errors))
    with (dest/"scores.json").open("x", encoding="utf-8") as out:
        json.dump(rows, out, allow_nan=False)
    print(stage, index, "complete", len(rows), "donor-seed predictions", flush=True)


def run(work, stage="development", device="cuda", folds=None):
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    if folds is None:
        folds = range(len(tasks(work, stage)[1]))
    for index in folds:
        one(work, stage, index, device)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--stage", default="development", choices=("development", "holdout"))
    cli.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    cli.add_argument("--folds", nargs="+", type=int)
    run(**vars(cli.parse_args()))
