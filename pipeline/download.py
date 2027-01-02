"""Fetch original GEO matrices and the required supplementary files."""
import argparse
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor

from .geo import SERIES, check_files, design, require

HOST = "https://ftp.ncbi.nlm.nih.gov/geo"


def fetch(url, path):
    if path.is_file():
        return
    temp = path.with_name(path.name+".part")
    if temp.is_symlink() or path.is_symlink():
        raise ValueError("Expected local regular files")
    # Use a fresh temporary output for each retry. Keep the original filenames
    # locally so that an existing GEO download can be verified and reused.
    cmd = ["curl", "--fail", "--silent", "--show-error", "--location",
           "--proto", "=https", "--proto-redir", "=https", "--retry", "4",
           "--retry-delay", "3", "--connect-timeout", "30", "--max-time", "1800",
           "--output", str(temp), url]
    if subprocess.run(cmd, stderr=subprocess.PIPE).returncode:
        raise RuntimeError("GEO transfer failed. Retry or supply the GEO files locally.")
    require(temp.stat().st_size > 0, "Empty GEO response")
    temp.replace(path)


def download(cohort, raw, workers):
    require(1 <= workers <= 3, "Use one to three simultaneous transfers")
    require(not raw.resolve().is_relative_to(Path(__file__).resolve().parents[1]),
            "Use a private data directory outside the repository")
    raw.mkdir(parents=True, exist_ok=True)
    series = SERIES[cohort]
    name = series+"_series_matrix.txt.gz"
    fetch(f"{HOST}/series/{series[:-3]}nnn/{series}/matrix/{name}", raw/name)
    records, _, _ = design(raw, cohort)
    files = [r[k] for r in records for k in ("rna", "bcr") if r[k]]

    def get(filename):
        gsm = filename.split("_")[0]
        require(re.fullmatch(r"GSM[0-9]+", gsm) and
                re.fullmatch(r"[a-zA-Z0-9_.+-]+", filename), "Invalid GEO member")
        fetch(f"{HOST}/samples/{gsm[:-3]}nnn/{gsm}/suppl/{quote(filename)}", raw/filename)

    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(get, files), 1):
            print(f"{cohort}: {i}/{len(files)}", flush=True)
    check_files(raw, cohort, records)
    print("Verified all GEO files")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cohort", choices=SERIES)
    cli.add_argument("raw", type=Path)
    cli.add_argument("--workers", type=int, default=2)
    download(**vars(cli.parse_args()))
