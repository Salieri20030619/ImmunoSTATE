"""Train one predefined donor split. No evaluation data are opened here."""
import argparse
from pathlib import Path

import numpy as np
import torch

from . import data, preprocess as pp
from .baselines import fit_ridge
from .loss import energy, within
from .model import build, forward


def train_arm(arm, examples, targets, scale, seed, epochs, device, augment=None):
    dim = examples[0][2].shape[1] if len(examples[0]) == 3 else 0
    net = build(arm, dim, seed).to(device).train()
    params = [p for p in net.parameters() if p.requires_grad]
    optim = torch.optim.AdamW(params, lr=3e-4, weight_decay=0.01)
    rng = np.random.default_rng(seed)
    trace = []
    for epoch in range(epochs):
        losses = []
        for i in rng.permutation(len(examples)):
            row = examples[i] if augment is None else augment(examples[i], epoch, int(i))
            inputs = [torch.as_tensor(a, device=device) for a in row]
            y, own = targets[i]
            optim.zero_grad(set_to_none=True)
            prediction = forward(net, arm, *inputs)
            loss = energy(prediction, y, own, scale)
            if not torch.isfinite(loss):
                raise ValueError("Non-finite loss")
            loss.backward()
            optim.step()
            losses.append(loss.detach())
        trace.append(float(torch.stack(losses).mean()))
    if not all(torch.isfinite(p).all() for p in params):
        raise ValueError("Non-finite parameters")
    state = {k: v.detach().cpu() for k, v in net.state_dict().items()
             if not k.startswith("gene_decoder.")}
    print(f"{arm}: {len(examples)*epochs} steps, final training V = {trace[-1]:.6g}")
    return dict(state=state, dim=dim, trace=trace)


def tensors(obj):
    """Keep the checkpoint compatible with torch.load(weights_only=True)."""
    if isinstance(obj, dict):
        return {k: tensors(v) for k, v in obj.items()}
    if isinstance(obj, np.ndarray):
        return torch.from_numpy(obj)
    return obj


def fit(cohort, root, fold, output, seed=42, epochs=20, device="cpu", genes=2000):
    fit_many(cohort, root, fold, [(seed, output)], epochs, device, genes)


def fit_many(cohort, root, fold, runs, epochs, device, genes=2000, main_only=False):
    """Share only deterministic preprocessing across seeds for one split."""
    if cohort not in ("sound", "wang") or epochs <= 0:
        raise ValueError("Invalid training configuration")
    train, test = data.split(fold)
    wang = cohort == "wang"
    panel, xs, receptors = None, [], []
    for donor in train:
        x, panel, bcr = data.sample(root, donor, 0, panel, receptor=wang)
        xs.append(x)
        receptors.append(bcr)
    transform, clouds = pp.fit_pca(xs, device, genes, block=3072 if wang else 4096)
    day = 7 if wang else 90
    targets = [pp.project(data.sample(root, k, day, panel)[0], transform) for k in train]
    floor = 1e-6 * transform["pcsd"]
    if wang:
        context = pp.fit_bcr(receptors)
        rows = [(x, *pp.encode_bcr(b, context)) for x, b in zip(clouds, receptors)]
        arms = {arm: rows for arm in ("rna", "mask", "table")}
        linear = {arm: fit_ridge(rows, targets, floor, arm) for arm in arms}
    else:
        groups = [pp.labels(x, panel[1]) for x in xs]
        context = pp.reference(clouds, groups)
        rows = [(pp.shrink(x, g, context),) for x, g in zip(clouds, groups)]
        arms = {"RI": rows, "RO": rows, "AO": [(x,) for x in clouds]}
        linear = {"ridge": fit_ridge(rows, targets, floor)}

    ys = [torch.as_tensor(y, dtype=torch.float64, device=device) for y in targets]
    goals = [(y, within(y)) for y in ys]
    if main_only:
        arms.pop("AO", None)
    for seed, output in runs:
        networks = {arm: train_arm(arm, samples, goals, transform["scale"], seed, epochs, device)
                    for arm, samples in arms.items()}
        checkpoint = dict(version=1, cohort=cohort, day=day, seed=seed, epochs=epochs,
                          test=test, panel=[v.tolist() for v in panel], transform=transform,
                          context=context, linear=linear, networks=networks)
        with output.open("xb") as f:
            torch.save(tensors(checkpoint), f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("sound", "wang"))
    parser.add_argument("root", type=Path)
    parser.add_argument("fold", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    fit(**vars(parser.parse_args()))
