"""Pack QC-filtered B cells. Cell barcodes and sequences stay out of the output."""
from collections import defaultdict
import re

import numpy as np
from scipy.sparse import csr_matrix


def non_ig(ids, gencode, hgnc):
    """GENCODE gene_type and HGNC locus_type mappings keyed by stable gene ID."""
    keep = []
    for value in ids:
        gene = value.split(".")[0]
        if gene not in gencode:
            raise ValueError("Incomplete GENCODE annotation")
        keep.append(not (gencode[gene].startswith("IG_") or
                         hgnc.get(gene, "").startswith("immunoglobulin")))
    return np.asarray(keep)


def paired_features(barcodes, contigs):
    """Join one library's filtered contigs to its D0 RNA rows, preserving order."""
    def yes(row, key):
        return str(row[key]).upper() in {"1", "T", "TRUE"}

    def family(name):
        match = re.match(r"^(IG[HKL][VJ][0-9]+)", name)
        if not match:
            raise ValueError("Missing V/J family")
        return match.group(1)

    if not len(barcodes) or len(set(barcodes)) != len(barcodes):
        raise ValueError("Require unique RNA cell keys within a library")
    groups = defaultdict(list)
    for r in contigs:
        if r["chain"] in {"IGH", "IGK", "IGL"} and all(
                yes(r, k) for k in ("high_confidence", "productive", "is_cell")):
            groups[r["barcode"]].append(r)
    paired, families, lengths = [], [], []
    for key in barcodes:
        chains = sorted(groups[key], key=lambda r: r["chain"])
        ok = (len(chains) == 2 and chains[0]["chain"] == "IGH"
              and chains[1]["chain"] in {"IGK", "IGL"}
              and all(yes(c, "full_length") for c in chains))
        paired.append(ok)
        if ok:
            if any(not c["cdr3"] or c["cdr3"] == "None" for c in chains):
                raise ValueError("Missing CDR3")
            families.append([family(c[k]) for c in chains for k in ("v_gene", "j_gene")])
            lengths.append([len(c["cdr3"]) for c in chains])
        else:
            families.append([""] * 4)
            lengths.append([-1, -1])
    return dict(paired=np.array(paired), families=np.array(families, dtype="U"),
                cdr3_lengths=np.array(lengths, dtype=np.int32))


def pack(root, donor, day, counts, ids, symbols, *, keep=None, bcr=None):
    """Write one sample from cells x genes integer counts, without densifying."""
    if not re.fullmatch("[A-Za-z0-9_-]+", donor) or day not in (0, 7, 90):
        raise ValueError("Use a local alias and day 0, 7 or 90")
    x = csr_matrix(counts, copy=True)
    if x.dtype.kind not in "iu" or (x.data < 0).any():
        raise ValueError("Expected nonnegative integer counts")
    ids, symbols = np.asarray(ids), np.asarray(symbols)
    if ids.shape != (x.shape[1],) or symbols.shape != ids.shape:
        raise ValueError("Panel size mismatch")
    if keep is not None:
        keep = np.asarray(keep)
        if keep.dtype.kind != "b" or keep.shape != ids.shape:
            raise ValueError("Expected a boolean gene mask")
        x, ids, symbols = x[:, keep], ids[keep], symbols[keep]
    x.sum_duplicates()
    x.eliminate_zeros()
    x.sort_indices()
    if bcr is not None and (day != 0 or set(bcr) != {"paired", "families", "cdr3_lengths"}
                            or any(len(v) != x.shape[0] for v in bcr.values())):
        raise ValueError("Expected aligned D0 receptor features")
    folder = root / donor
    folder.mkdir(exist_ok=True, parents=True)
    if folder.is_symlink():
        raise ValueError("Use a regular donor directory")
    with (folder / f"d{day}.npz").open("xb") as out:
        np.savez_compressed(out, donor=donor, day=day, data=x.data, indices=x.indices,
                            indptr=x.indptr, ids=ids.astype("U"), symbols=symbols.astype("U"),
                            **(bcr or {}))
