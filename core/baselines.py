"""Ridge predicts a donor-level shift and coordinate-wise log scale change."""
import numpy as np


def features(x, floor, bcr=None, arm="rna"):
    moments = np.r_[x.mean(0, dtype="d"), np.maximum(x.std(0, dtype="d"), floor)]
    if arm == "rna":
        return moments
    mask, table = bcr
    moments = np.r_[moments, mask.mean(dtype="d")]
    if arm == "mask":
        return moments
    used = table[mask[:, 0] == 1].astype("d")
    summary = (np.r_[used.mean(0), used[:, -2:].std(0)] if len(used)
               else np.zeros(table.shape[1] + 2))
    return np.r_[moments, summary]


def fit_ridge(inputs, targets, floor, arm="rna"):
    a = np.stack([features(row[0], floor, row[1:], arm) for row in inputs])
    b = np.stack([features(y, floor) for y in targets])
    delta = np.column_stack((b[:, :50]-a[:, :50], np.log(b[:, 50:])-np.log(a[:, 50:100])))
    mean, sd = a.mean(0), a.std(0)
    sd[sd < 1e-10] = 1
    z = (a-mean)/sd
    intercept = delta.mean(0)
    beta = z.T @ np.linalg.solve(z @ z.T + len(z)*np.eye(len(z)), delta-intercept)
    return dict(mean=mean, sd=sd, beta=beta, intercept=intercept)


def ridge(row, fit, floor, arm="rna"):
    x = row[0]
    a = features(x, floor, row[1:], arm)
    delta = (a-fit["mean"])/fit["sd"] @ fit["beta"] + fit["intercept"]
    return (x-a[:50])*np.exp(delta[50:]) + a[:50] + delta[:50]


def equal_mixture(neural, linear):
    # Each cloud has N equally weighted points. A mixture retains both supports.
    if neural.shape != linear.shape:
        raise ValueError("Equal mass per model requires equal point counts")
    return np.concatenate([neural, linear], axis=0)
