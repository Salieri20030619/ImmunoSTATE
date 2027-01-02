"""All fitted quantities here come exclusively from training D0 cells."""
import numpy as np
import torch


def median_distance(points, device, block=3072):
    """Exact median over unordered pairs. Locate central ranks, then select."""
    x = torch.as_tensor(np.concatenate(points), device=device)
    n = len(x)
    count = n * (n - 1) // 2

    def chunks():
        for i in range(0, n, block):
            for j in range(i, n, block):
                d = torch.cdist(x[i:i+block], x[j:j+block])
                if i == j:
                    yield d[torch.ones_like(d, dtype=torch.bool).triu(1)]
                else:
                    yield d.flatten()

    bound = float(2 * x.norm(dim=1).max().ceil() + 1)
    hist = torch.zeros(4096, device=device, dtype=torch.long)
    for d in chunks():
        hist += torch.histc(d, bins=len(hist), min=0, max=bound).long()
    if int(hist.sum()) != count:
        raise ValueError("Pair count mismatch")
    ranks = np.array([(count-1)//2, count//2])
    bins = np.searchsorted(hist.cumsum(0).cpu().numpy(), ranks+1)
    middle = []
    for pos in np.unique(bins):
        lo, hi = (pos-1)*bound/len(hist), (pos+2)*bound/len(hist)
        below, selected = 0, []
        for d in chunks():
            below += int((d < lo).sum())
            selected.append(d[(d >= lo) & (d < hi)].cpu().numpy())
        values = np.concatenate(selected)
        indices = ranks[bins == pos] - below
        if indices.min() < 0 or indices.max() >= len(values):
            raise ValueError("Median bracket mismatch")
        values.partition(indices)
        middle.extend(float(values[k]) for k in indices)
    scale = sum(middle)/2
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Degenerate D0 distribution")
    return scale


def project(x, fit):
    z = (x[:, fit["hvg"]].toarray().astype("d") - fit["mu"]) / fit["sd"]
    return np.ascontiguousarray(z @ fit["loadings"], dtype="f")


def fit_pca(xs, device, genes=2000, block=3072):
    def moment(x, power):
        return np.bincount(x.indices, weights=x.data.astype("d") ** power,
                           minlength=x.shape[1]) / x.shape[0]

    mu = sum(moment(x, 1) for x in xs) / len(xs)
    var = sum(moment(x, 2) for x in xs) / len(xs) - mu**2
    hvg = np.argsort(-var, kind="stable")[:genes]
    if len(hvg) != genes or var[hvg].min() <= 0 or genes < 50:
        raise ValueError("Insufficient variable genes")
    sd = np.sqrt(var[hvg])
    cov = torch.zeros((genes, genes), device=device, dtype=torch.double)
    for x in xs:
        z = torch.as_tensor((x[:, hvg].toarray().astype("d") - mu[hvg])/sd, device=device)
        cov.addmm_(z.T, z, alpha=1/(len(xs)*len(z)))
    eigen, vectors = torch.linalg.eigh(cov)
    if not torch.isfinite(eigen).all() or eigen[-50] <= 0:
        raise ValueError("PCA requires 50 nondegenerate components")
    v = vectors[:, -50:].flip(1).cpu().numpy()
    v *= np.sign(v[np.abs(v).argmax(0), np.arange(50)])
    fit = dict(mu=mu[hvg], sd=sd, hvg=hvg, loadings=v,
               pcsd=eigen[-50:].flip(0).sqrt().cpu().numpy())
    clouds = [project(x, fit) for x in xs]
    fit["scale"] = median_distance(clouds, device, block)
    return fit, clouds


MARKERS = ("MZB1", "JCHAIN", "TCL1A", "IGHD", "FCER2", "CD27", "AIM2", "TNFRSF13B")


def labels(x, symbols):
    if any(np.count_nonzero(symbols == name) != 1 for name in MARKERS):
        raise ValueError("Resolve missing or ambiguous reference markers")
    hits = x[:, [np.flatnonzero(symbols == name)[0] for name in MARKERS]].toarray() > 0
    return np.select([hits[:, :2].all(1), hits[:, 2:5].sum(1) >= 2,
                      hits[:, 5:].any(1)], [0, 1, 2], default=3)


def reference(clouds, groups):
    centers = []
    for k in range(4):
        means = [a[g == k].mean(0, dtype="d") for a, g in zip(clouds, groups) if (g == k).any()]
        if len(means) < 2:
            raise ValueError("Each marker group needs at least two training donors")
        centers.append(np.mean(means, axis=0))
    ref = np.stack(centers)
    origin = np.mean([(a - ref[g]).mean(0) for a, g in zip(clouds, groups)], axis=0)
    return dict(ref=ref, origin=origin)


def shrink(x, group, fit):
    shift = (x - fit["ref"][group]).mean(0) - fit["origin"]
    return (x - 0.5 * shift).astype("f")


def fit_bcr(inputs):
    vocab = [sorted({str(s) for m, f, _ in inputs for s in f[m, i]}) for i in range(4)]
    lengths = [a[m].astype("d") for m, _, a in inputs if m.any()]
    if len(lengths) != len(inputs):
        raise ValueError("Each training donor needs paired BCR observations")
    center = np.mean([v.mean(0) for v in lengths], axis=0)
    scale = np.sqrt(np.mean([((v-center)**2).mean(0) for v in lengths], axis=0))
    scale[scale < 1e-8] = 1
    return dict(vocab=vocab, center=center, scale=scale)


def encode_bcr(value, spec):
    m, families, lengths = value
    blocks = []
    for i, vocab in enumerate(spec["vocab"]):
        lookup = {s: j for j, s in enumerate(vocab)}
        ix = [lookup.get(s, len(vocab)) for s in families[m, i]]
        a = np.zeros((len(m), len(vocab)+1), dtype="f")
        a[m] = np.eye(len(vocab)+1, dtype="f")[ix]
        blocks.append(a)
    b = np.zeros((len(m), 2), dtype="f")
    b[m] = (lengths[m].astype("d") - spec["center"]) / spec["scale"]
    return m[:, None].astype("f"), np.column_stack([*blocks, b])
