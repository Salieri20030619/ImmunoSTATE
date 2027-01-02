"""Load a fitted fold and produce distributions using only D0."""
import argparse
from pathlib import Path

import numpy as np
import torch

from . import data, preprocess as pp
from .baselines import equal_mixture, ridge
from .model import build, forward


def arrays(obj):
    if isinstance(obj, dict):
        return {k: arrays(v) for k, v in obj.items()}
    return obj.numpy() if isinstance(obj, torch.Tensor) else obj


def load(path, donor):
    ck = torch.load(path, map_location="cpu", weights_only=True)
    if ck["version"] != 1 or donor not in ck["test"]:
        raise ValueError("Wrong checkpoint version or donor outside the test split")
    for key in ("transform", "context", "linear"):
        ck[key] = arrays(ck[key])
    return ck


@torch.inference_mode()
def predict(checkpoint, root, donor, device="cpu"):
    ck = load(checkpoint, donor)
    wang = ck["cohort"] == "wang"
    x, panel, bcr = data.sample(root, donor, 0, ck["panel"], receptor=wang)
    base = pp.project(x, ck["transform"])
    floor = 1e-6 * ck["transform"]["pcsd"]
    if wang:
        row = (base, *pp.encode_bcr(bcr, ck["context"]))
        clouds = {"copy": base}
        for arm, linear in ck["linear"].items():
            clouds["ridge_" + arm] = ridge(row, linear, floor, arm)
    else:
        row = (pp.shrink(base, pp.labels(x, panel[1]), ck["context"]),)
        clouds = {"copyR": row[0], "ridge": ridge(row, ck["linear"]["ridge"], floor)}

    for arm, info in ck["networks"].items():
        model = build(arm, info["dim"], ck["seed"])
        missing, extra = model.load_state_dict(info["state"], strict=False)
        allowed = {k for k in model.state_dict() if k.startswith("gene_decoder.")}
        if extra or set(missing) != allowed:
            raise ValueError("Incompatible network state")
        model.to(device).eval()
        inputs = (base,) if arm == "AO" else row
        args = [torch.as_tensor(a, device=device) for a in inputs]
        clouds[arm] = forward(model, arm, *args).cpu().numpy()
    if not wang:
        clouds["F"] = equal_mixture(clouds["RI"], clouds["ridge"])
        clouds["OR"] = equal_mixture(clouds["RO"], clouds["ridge"])
    for key, values in clouds.items():
        n = len(base) * (2 if key in ("F", "OR") else 1)
        if values.shape != (n, 50) or not np.isfinite(values).all():
            raise ValueError("Invalid forecast")
    return clouds


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("donor")
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    result = predict(args.checkpoint, args.root, args.donor, args.device)
    with args.output.open("xb") as out:
        np.savez_compressed(out, **result)
    print({k: v.shape for k, v in result.items()})
