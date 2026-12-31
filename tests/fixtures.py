"""Deterministic UI fixtures. Neither research observations nor trained predictions."""

from random import Random
from statistics import mean, stdev

from immunostate.data import Bundle, KEYS, SEEDS, WEB, case


def cloud(rng, n, shift):
    counts = [0] * (48 * 48)
    edge = 0
    for _ in range(n):
        mode = rng.random() > 0.76
        x = round(rng.gauss(20 + shift + 10 * mode, 3.1))
        y = round(rng.gauss(22 + shift - 8 * mode, 4.3))
        edge += not (0 <= x < 48 and 0 <= y < 48)
        counts[min(47, max(0, y)) * 48 + min(47, max(0, x))] += 1
    return dict(n=n, bins=counts, edge=edge)


def combine(left, right):
    return dict(
        n=left["n"] + right["n"],
        edge=left["edge"] + right["edge"],
        bins=[a + b for a, b in zip(left["bins"], right["bins"])],
    )


def comparison(records, ref, method):
    x = mean(row[ref] for row in records)
    y = mean(row[method] for row in records)
    diff = [row[ref] - row[method] for row in records]
    return dict(
        reference=x,
        model=y,
        mean=x - y,
        rel=100 * (1 - y / x),
        n=len(records),
        wins=sum(d > 0 for d in diff),
        best=max(diff),
        worst=min(diff),
    )


def series(matrix, methods):
    runs, summary = {}, {}
    for tag, (ref, method) in methods.items():
        items = [comparison(row, ref, method) for row in matrix]
        rel = [v["rel"] for v in items]
        always = sum(all(x[ref] > x[method] for x in donor) for donor in zip(*matrix))
        summary[tag] = dict(mean=mean(rel), sd=stdev(rel), always=always)
        runs[tag] = items
    return runs, summary


def sample_figure(title, lines):
    """Use a text-only example instead of copying research figures into the demo."""
    rows = "".join(
        f'<text x="80" y="{240+i*70}" font-size="30">{line}</text>'
        for i, line in enumerate(lines)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675">'
        f'<rect width="1200" height="675" fill="#fff"/>'
        f'<g font-family="sans-serif" fill="#153148"><text x="80" y="75" '
        f'font-size="26" fill="#00746d">ImmunoSTATE　/　合成示例</text>'
        f'<text x="80" y="150" font-weight="bold" font-size="42">{title}</text>{rows}'
        f'<text x="80" y="612" font-size="24" fill="#4d6781">仅演示交互和数值格式，未加载研究结果或模型。</text></g></svg>'
    ).encode()


def example():
    rng = Random(314159)
    cases, seed_scores = {}, {}
    # Scores are UI examples, deliberately independent of the illustrative grids.
    for k in KEYS:
        is_s = k.startswith("S")
        n = rng.randrange(800, 1800)
        base = cloud(rng, n, 0)
        target = cloud(rng, rng.randrange(900, 1600), 2.0)
        if is_s:
            scores = dict(
                RI=rng.uniform(0.04, 0.07),
                RO=rng.uniform(0.05, 0.075),
                F=rng.uniform(0.045, 0.08),
                ridge=rng.uniform(0.05, 0.08),
                copyR=rng.uniform(0.045, 0.07),
            )
            grids = {
                name: cloud(rng, n, offset)
                for name, offset in [("RI", 1.9), ("RO", 1.6), ("ridge", 2.7), ("copyR", 0.4)]
            }
            grids["F"] = combine(grids["RI"], grids["ridge"])
        else:
            seed_scores[k] = {
                seed: dict(
                    rna=rng.uniform(0.06, 0.1),
                    mask=rng.uniform(0.045, 0.065),
                    table=rng.uniform(0.045, 0.07),
                )
                for seed in SEEDS
            }
            scores = seed_scores[k]["42"]
            grids = {name: cloud(rng, n, i + 1) for i, name in enumerate(scores)}
        cases[k] = case(
            k,
            dict(
                key=k, day=90 if is_s else 7, base=base, target=target, grids=grids, scores=scores
            ),
        )

    holdout = [r["scores"] for k, r in cases.items() if k.startswith("S")]
    wang = [[r[seed] for r in seed_scores.values()] for seed in SEEDS]
    development = [
        [
            dict(
                RO=rng.uniform(0.06, 0.09),
                RI=rng.uniform(0.04, 0.07),
                RC=rng.uniform(0.06, 0.085),
                ridge=rng.uniform(0.04, 0.08),
                copyR=rng.uniform(0.04, 0.075),
            )
            for _ in range(53)
        ]
        for _ in SEEDS
    ]
    comparisons = {
        "RO": ("RO", "RI"),
        "RC": ("RC", "RI"),
        "Rridge": ("ridge", "RI"),
        "Rcopy": ("copyR", "RI"),
    }
    multimodal = {
        "STmask": ("rna", "mask"),
        "STcontent": ("mask", "table"),
        "STtotal": ("rna", "table"),
    }
    ev = dict(seeds=list(SEEDS), summary={})
    for group, matrix in [
        ("sl", development),
        ("same", [a[:16] for a in development]),
        ("cross", [a[16:] for a in development]),
        ("wang", wang),
    ]:
        ev[group], ev["summary"][group] = series(
            matrix, multimodal if group == "wang" else comparisons
        )
    pairs = [comparison(holdout, "RO", m) for m in ("F", "RI")]
    ev["hold"] = dict(primary=pairs[0], secondary=pairs[1], seed=42)
    pairs.extend(comparison(wang[0], ref, model) for ref, model in multimodal.values())
    figures = (
        (WEB / "architecture.svg").read_bytes(),
        sample_figure(
            "开发组　/　架构对照",
            [
                f'种子 {seed}　　对照 {v["reference"]:.6f}　　适配 {v["model"]:.6f}'
                for seed, v in zip(SEEDS, ev["sl"]["RO"])
            ],
        ),
        sample_figure(
            "多模态　/　输入比较",
            [
                f'种子 {seed}　　标记增量 {a["rel"]:+.2f}%　　内容增量 {b["rel"]:+.2f}%'
                for seed, a, b in zip(SEEDS, ev["wang"]["STmask"], ev["wang"]["STcontent"])
            ],
        ),
        sample_figure(
            "单种子　/　方法比较",
            [
                f"{title}　　{mean(r[method] for r in holdout):.6f}"
                for method, title in [
                    ("RO", "官方 ST"),
                    ("RI", "ImmunoSTATE"),
                    ("F", "等权融合"),
                    ("ridge", "强岭回归"),
                    ("copyR", "收缩起点"),
                ]
            ],
        ),
    )
    return Bundle(cases, seed_scores, ev, dict(dev=dict(n=53), pairs=pairs), figures, False)
