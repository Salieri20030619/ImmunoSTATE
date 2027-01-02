"""Read one donor at a time. Split membership is fixed before fitting."""
import json
import re

import numpy as np
from scipy.sparse import csr_matrix


def split(path):
    def unique_keys(items):
        if len(dict(items)) != len(items):
            raise ValueError("Duplicate split key")
        return dict(items)

    spec = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if set(spec) != {"train", "test"} or not all(isinstance(x, list) for x in spec.values()):
        raise ValueError("Expected train and test lists")
    train, test = spec["train"], spec["test"]
    ids = train + test
    if len(train) < 2 or not test or not all(re.fullmatch("[A-Za-z0-9_-]+", x) for x in ids):
        raise ValueError("Invalid donor aliases or split sizes")
    if len(set(x.casefold() for x in ids)) != len(ids):
        raise ValueError("Repeated donor or train/test overlap")
    return train, test


def sample(root, donor, day, panel=None, receptor=False):
    """NPZ stores CSR cells x genes plus ordered gene metadata and optional BCR."""
    path = root / donor / f"d{day}.npz"
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Use separate regular files per donor")
    with np.load(path, allow_pickle=False) as f:
        if f["donor"].item() != donor or f["day"].item() != day:
            raise ValueError("Donor or time point mismatch")
        ids, symbols = f["ids"], f["symbols"]
        if (ids.ndim != 1 or ids.shape != symbols.shape or ids.dtype.kind != "U"
                or symbols.dtype.kind != "U" or len(set(ids)) != len(ids)
                or np.any(ids == "") or np.any(symbols == "")):
            raise ValueError("Expected unique gene IDs and aligned symbols")
        if panel is not None and not all(np.array_equal(a, b) for a, b in zip(panel, (ids, symbols))):
            raise ValueError("Gene identity or order changed")
        values, indices, ptr = (f[k] for k in ("data", "indices", "indptr"))
        if any(a.ndim != 1 or a.dtype.kind not in "iu" for a in (values, indices, ptr)):
            raise ValueError("Expected integer CSR arrays")
        n = len(ptr) - 1
        if (n < 64 or ptr[0] != 0 or ptr[-1] != len(values) or len(indices) != len(values)
                or np.any(ptr[1:] <= ptr[:-1]) or np.any(values <= 0)
                or np.any(indices >= len(ids)) or np.any(indices < 0)):
            raise ValueError("Malformed, undersized or empty count matrix")
        x = csr_matrix((values.astype("f"), indices, ptr), shape=(n, len(ids)))
        x.check_format(full_check=True)
        if not x.has_canonical_format:
            raise ValueError("Sort indices and merge duplicates before export")
        total = np.add.reduceat(x.data, x.indptr[:-1])
        np.log1p(x.data * np.repeat(10000 / total, np.diff(x.indptr)), out=x.data)
        if not np.isfinite(x.data).all():
            raise ValueError("Non-finite expression")
        bcr = None
        if receptor:
            m, a, b = (f[k] for k in ("paired", "families", "cdr3_lengths"))
            if (m.dtype.kind != "b" or m.shape != (n,) or a.dtype.kind != "U"
                    or a.shape != (n, 4) or b.shape != (n, 2) or b.dtype.kind != "i"
                    or (a[~m] != "").any() or (b[~m] != -1).any()
                    or (a[m] == "").any() or (b[m] <= 0).any()):
                raise ValueError("Invalid paired BCR rows")
            bcr = m, a, b
    return x, (ids, symbols), bcr
