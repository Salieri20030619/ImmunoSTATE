"""Reconstruct count inputs from the original GEO files, one specimen at a time."""
import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h5py
import numpy as np
from scipy.io import mmread
from scipy.sparse import csc_matrix
from threadpoolctl import threadpool_limits

from core.prepare import pack, paired_features
from .geo import check_files, design, require

# Inclusive, zero-based GENCODE v28/HGNC exclusion intervals. Bound to both
# gene identifiers and symbols, before dropping any genes or normalizing.
IG = [(1697,1697), (4010,4010), (4026,4108), (4111,4111), (4157,4159),
      (4164,4171), (4357,4357), (14904,14904), (15784,15784), (16086,16086),
      (16129,16130), (16134,16134), (19216,19216), (23756,23759), (23761,23783),
      (23785,23803), (23805,23832), (23834,23840), (23842,23875), (23877,23943),
      (23947,23947), (23954,23958), (23970,23973), (23980,23983), (25828,25830),
      (25842,25842), (25844,25847), (25849,25850), (25864,25866), (25868,25869),
      (28543,28543), (32174,32178), (32307,32309), (32311,32326), (32331,32348),
      (32353,32357), (32359,32364), (32366,32390), (32392,32405), (32471,32471),
      (32608,32608), (32615,32615), (32618,32618), (33047,33047)]


def panel(ids, names):
    text = "\n".join(a+"\t"+b for a, b in zip(ids, names))
    require(len(ids) == len(names) == 33538 and hashlib.sha256(text.encode()).hexdigest()
            == "b7a73df00ba040a3e39f4c13a9289967b977339a40622c1e78cb6b596f8b5bd5",
            "Unexpected study gene panel")
    keep = np.ones(len(ids), dtype=bool)
    for lo, hi in IG:
        keep[lo:hi+1] = False
    require(keep.sum() == 33124, "Invalid Ig exclusion")
    return keep


def sound(path):
    with h5py.File(path) as f:
        a = f["matrix"]
        o = a["observations"]
        ids, names = [a["features"][k][:].astype("U") for k in ("id", "name")]
        x = csc_matrix((a["data"][:], a["indices"][:], a["indptr"][:]),
                       shape=(len(ids), len(a["barcodes"])))
        require(np.array_equal(o["cell_uuid"][:], a["barcodes"][:]) and
                set(o["hto_category"][:]) == {b"singlet"}, "Cell identity mismatch")
        keys = zip(*(o[k][:] for k in ("batch_id", "pool_id", "chip_id", "well_id")))
        _, well = np.unique([b"/".join(k) for k in keys], return_inverse=True)
    return x, ids, names, well, None


def contents(path, keys):
    data = {}
    with tarfile.open(path, "r|gz") as f:
        for m in f:
            key = Path(m.name).name
            if key in keys and m.isfile():
                require(key not in data, "Repeated file in archive")
                data[key] = f.extractfile(m).read()
    require(set(data) == set(keys), "Incomplete archive")
    return data


def wang(path):
    data = contents(path, ["features.tsv", "barcodes.tsv", "matrix.mtx"])
    with threadpool_limits(1):
        x = mmread(io.BytesIO(data["matrix.mtx"])).tocsc()
    features = [r.split("\t") for r in data["features.tsv"].decode().splitlines()]
    ids, names = [np.array([r[k] for r in features]) for k in (0, 1)]
    keys = np.array(data["barcodes.tsv"].decode().splitlines())
    require(len(keys) == len(set(keys)) == x.shape[1], "Invalid RNA barcodes")
    return x, ids, names, np.zeros(len(keys), dtype=int), keys


def b_cells(x, names):
    index = {k: i for i, k in enumerate(names)}

    def block(genes):
        return x[[index[k] for k in genes.split()]].toarray()

    def hits(genes, n=1):
        return (block(genes) >= n).sum(0)

    core = hits("CD79A CD79B MS4A1 CD19 CD22 BANK1 BLK PAX5 CD180 FCRL1 CD72")
    secretory = hits("MZB1 JCHAIN XBP1 SDC1 DERL3 PRDM1 FKBP11 TNFRSF17", 2)
    defining = hits("JCHAIN MZB1 SDC1 DERL3 TNFRSF17", 2)
    ig = block("IGKC IGLC1 IGLC2 IGLC3 IGHM IGHG1 IGHG2 IGHG3 IGHG4 IGHA1 IGHA2 IGHD")
    plasma = ((hits("LILRA4 CLEC4C") == 0) & (secretory >= 3) &
              (defining >= 2) & (ig.sum(0) >= 2))
    use = (core >= 2) | plasma
    for lineage in ("CD3D CD3E CD3G TRAC TRBC1 CD247", "KLRD1 GNLY NKG7 PRF1 KLRF1",
                    "LYZ LST1 FCN1 S100A8 S100A9 AIF1 FCER1G TYROBP",
                    "HBB HBA1 HBA2 AHSP", "PPBP PF4 GP9 ITGA2B"):
        use &= hits(lineage, 2) < 2
    return use


def singlets(x, well, qc, seed, work):
    require(x.has_canonical_format and x.data.dtype.kind in "iu" and
            0 < x.data.min() and x.data.max() <= 65535, "Unexpected count format")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        inp, out = Path(tmp)/"counts.bin", Path(tmp)/"qc.bin"
        with inp.open("wb") as f:
            np.array([*x.shape, x.nnz], dtype="<i4").tofile(f)
            for data, dtype in [(x.indptr, "<i4"), (x.indices, "<u2"), (x.data, "<u2"),
                                (well, "<i4"), (qc, "u1")]:
                data.astype(dtype, copy=False).tofile(f)
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
        subprocess.run(["Rscript", "--vanilla", str(Path(__file__).with_name("doublets.R")),
                        str(inp), str(out), str(seed)], env=env, check=True)
        status = np.fromfile(out, dtype="<i4")
    require(len(status) == x.shape[1] and np.isin(status, [-1, 0, 1]).all(),
            "Incomplete doublet calls")
    return status == 0


def one(job):
    raw, work, cohort, row = job
    source = raw/row["rna"]
    x, ids, names, wells, cells = (sound if cohort == "sound" else wang)(source)
    keep = panel(ids, names)
    umi = np.asarray(x.sum(0, dtype=np.int64)).ravel()
    mt = np.asarray(x[np.char.startswith(names, "MT-")].sum(0, dtype=np.int64)).ravel()
    qc = (np.diff(x.indptr) >= 200) & (umi >= 500) & (5*mt <= umi)
    use = qc & singlets(x, wells, qc, row["seed"], work) & b_cells(x, names)
    bcr = None
    if row["bcr"]:
        key = "filtered_contig_annotations.csv"
        data = contents(raw/row["bcr"], [key])[key]
        contigs = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        chains = Counter()
        for r in contigs:
            if r["chain"] in ("IGH", "IGK", "IGL") and all(
                    r[k].upper() in ("1", "TRUE", "T") for k in ("is_cell", "productive", "high_confidence")):
                chains[r["barcode"], r["chain"] == "IGH"] += 1
        use &= np.array([max(chains[k, True], chains[k, False]) < 2 for k in cells])
        bcr = paired_features(cells[use], contigs)
    require(use.sum() >= 64, "Insufficient B cells")
    pack(work/"counts", row["alias"], row["day"], x[:, use].T, ids, names,
         keep=keep if cohort == "wang" else None, bcr=bcr)
    return int(use.sum())


def prepare(cohort, raw, work, workers):
    records, folds, extra = design(raw, cohort)
    check_files(raw, cohort, records)
    work.mkdir(parents=True, exist_ok=False)
    jobs = [(raw, work, cohort, r) for r in records]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        sizes = list(pool.map(one, jobs))
    spec = dict(cohort=cohort, folds=folds, **extra)
    (work/"study.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(cohort, len(sizes), "samples,", sum(sizes), "B cells")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("sound", "wang"))
    parser.add_argument("raw", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    prepare(**vars(parser.parse_args()))
