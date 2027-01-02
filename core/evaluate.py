"""Optional post-fit evaluation. Only this step reads test follow-up counts."""
import argparse
import json
from pathlib import Path

import torch

from .data import sample
from .loss import score
from .predict import load, predict
from .preprocess import project


def evaluate(checkpoint, root, donor, device="cpu"):
    # Recompute from the same checkpoint rather than trusting an unrelated NPZ.
    clouds = predict(checkpoint, root, donor, device)
    ck = load(checkpoint, donor)
    counts, _, _ = sample(root, donor, ck["day"], ck["panel"])
    target = project(counts, ck["transform"])
    return {k: score(x, target, ck["transform"]["scale"], device) for k, x in clouds.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("donor")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    torch.set_num_threads(1)
    torch.backends.cuda.matmul.allow_tf32 = False
    print(json.dumps(evaluate(**vars(parser.parse_args())), allow_nan=False))
