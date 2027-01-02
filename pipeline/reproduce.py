"""One command per study. No source data, checkpoints or cloud credentials needed."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


def reproduce(cohort, root, device, workers, controls):
    if root.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Choose a private study directory outside the checkout")
    if not shutil.which("Rscript") or not shutil.which("curl"):
        raise RuntimeError("Put the QC environment on PATH and install curl")
    if controls and cohort != "wang":
        raise ValueError("Pairing controls apply to Wang")
    if device == "cuda":
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable. Check PyTorch and the driver or select --device cpu")
    raw = root/(cohort+"-raw")
    work = root/(cohort+"-work")
    if work.exists():
        raise FileExistsError("Work directory exists. See the guide for partial runs.")

    def invoke(module, *args):
        subprocess.run([sys.executable, "-m", "pipeline."+module, *map(str, args)], check=True)

    invoke("download", cohort, raw)
    invoke("preprocess", cohort, raw, work, "--workers", workers)
    invoke("run", work, "--device", device)
    if cohort == "sound":
        invoke("run", work, "--device", device, "--stage", "holdout")
    if controls:
        invoke("controls", work, "--device", device, "--verify")
    invoke("report", work, "--verify")
    if cohort == "sound":
        invoke("report", work, "--stage", "holdout", "--verify")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cohort", choices=("wang", "sound"))
    cli.add_argument("root", type=Path)
    cli.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    cli.add_argument("--workers", type=int, default=1)
    cli.add_argument("--controls", action="store_true")
    reproduce(**vars(cli.parse_args()))
