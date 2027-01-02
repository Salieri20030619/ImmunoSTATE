"""Energy distance V statistic. Cell correspondence is not required."""
import torch


def within(x):
    d = torch.cdist(x, x)
    return (d.sum() - d.diagonal().sum()) / len(x)**2


def energy(prediction, target, target_within, scale):
    x = prediction.double()
    return (2*torch.cdist(x, target).mean() - within(x) - target_within)/scale


@torch.inference_mode()
def score(prediction, target, scale, device="cpu", block=768):
    """Evaluate all point pairs, bounding memory even for mixture outputs."""
    def average(a, b):
        total = 0.0
        for i, x in enumerate(a.split(block)):
            for j, y in enumerate(b.split(block)):
                d = torch.cdist(x, y)
                if a is b and i == j:
                    d.fill_diagonal_(0)
                total += float(d.sum())
        return total/(len(a)*len(b))

    x, y = [torch.as_tensor(a, dtype=torch.float64, device=device) for a in (prediction, target)]
    value = (2*average(x, y) - average(x, x) - average(y, y))/scale
    if not -1e-9 <= value < float("inf"):
        raise ValueError("Invalid distribution score")
    return value
