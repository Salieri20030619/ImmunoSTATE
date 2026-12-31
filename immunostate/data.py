"""Read only the presentation payload. No training files or raw expression matrices."""

from dataclasses import dataclass
import json
import math
from math import isfinite
from pathlib import Path

SEEDS = ("42", "123", "2026")
METHODS = {
    "S": ("RI", "RO", "F", "ridge", "copyR"),
    "W": ("rna", "mask", "table"),
}
KEYS = tuple(
    f"{group}{i:02}" for group, count in (("S", 12), ("W", 6)) for i in range(1, count + 1)
)
WEB = Path(__file__).parent / "web"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def valid_grid(grid):
    n, bins, edge = grid["n"], grid["bins"], grid["edge"]
    if (
        type(n) is not int
        or n <= 0
        or type(edge) is not int
        or not 0 <= edge <= n
        or not isinstance(bins, list)
        or len(bins) != 48 * 48
        or any(type(x) is not int or x < 0 for x in bins)
        or sum(bins) != n
    ):
        raise ValueError("Malformed grid, count or edge total")
    return {"n": n, "bins": bins, "edge": edge}


def valid_scores(key, data):
    if set(data) != set(METHODS[key[0]]) or any(
        type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in data.values()
    ):
        raise ValueError(f"Invalid scores: {key}")
    return data


def case(key, row):
    if key not in KEYS or row["key"] != key or row["day"] != (90 if key[0] == "S" else 7):
        raise ValueError(f"Unexpected case: {key}")
    base = valid_grid(row["base"])
    grids = {name: valid_grid(row["grids"][name]) for name in METHODS[key[0]]}
    for name, grid in grids.items():
        if grid["n"] != base["n"] * (2 if name == "F" else 1):
            raise ValueError(f"Unexpected prediction size: {key}/{name}")
    return dict(
        key=key,
        day=row["day"],
        base=base,
        grids=grids,
        target=valid_grid(row["target"]),
        scores=valid_scores(key, row["scores"]),
    )


@dataclass(frozen=True)
class Bundle:
    cases: dict
    seeds: dict
    evidence: dict
    summary: dict
    figures: tuple
    bundled: bool = False

    def __post_init__(self):
        if set(self.cases) != set(KEYS) or set(self.seeds) != {
            k for k in KEYS if k.startswith("W")
        }:
            raise ValueError("Expected 12 S and 6 W replay slots")
        if self.evidence["seeds"] != list(SEEDS) or len(self.figures) != 4:
            raise ValueError("Wrong seed order or figure count")
        for key, scores in self.seeds.items():
            if set(scores) != set(SEEDS) or scores["42"] != self.cases[key]["scores"]:
                raise ValueError(f"Seed 42 mismatch: {key}")
            for score in scores.values():
                valid_scores(key, score)
        if len(self.summary["pairs"]) != 5:
            raise ValueError("Five comparison rows required")
        for i, item in enumerate(self.summary["pairs"]):
            pair = Pair(**item)
            if i < 2:
                other = self.evidence["hold"][("primary", "secondary")[i]]
            else:
                other = self.evidence["wang"][("STmask", "STcontent", "STtotal")[i - 2]][0]
            pair.validate(
                round(other["reference"], 6), round(other["model"], 6), 12 if i < 2 else 6
            )
            if pair.wins != other["wins"]:
                raise ValueError("Summary and evidence disagree")
        for task, comps in (
            ("sl", ("RO", "RC", "Rridge", "Rcopy")),
            ("wang", ("STmask", "STtotal", "STcontent")),
            ("same", ("RO",)),
            ("cross", ("RO",)),
        ):
            for key in comps:
                for record in self.evidence[task][key]:
                    if type(record["n"]) != int or type(record["wins"]) != int:
                        raise ValueError("Expected integer counts")
                if (
                    task in ("sl", "wang")
                    and type(self.evidence["summary"][task][key]["always"]) != int
                ):
                    raise ValueError("Expected an integer agreement count")
        # Reject invalid JSON numbers before serializing for a browser.
        json.dumps([self.summary, self.evidence], allow_nan=False)

    def initial(self, offline):
        if offline:
            return {k: {**row, **self.followup(k)} for k, row in self.cases.items()}
        return {
            k: {name: row[name] for name in ("key", "day", "base")}
            for k, row in self.cases.items()
        }

    def followup(self, key):
        row = self.cases[key]
        answer = dict(scores=row["scores"], target=row["target"])
        if key.startswith("W"):
            answer["seedScores"] = self.seeds[key]
        return answer


def read_bundle(root=None):
    """The packaged replay is the only default. Missing assets fail closed."""
    bundled = root is None
    if bundled:
        assets = Path(__file__).resolve().parent / "replay"
        cases_dir = assets / "cases"
        figures = (WEB / "architecture.svg",) + tuple(
            assets / f"Fig{i}.svg" for i in range(2, 5)
        )
    else:
        root = Path(root).resolve(strict=True)
        assets = root / "assets" if (root / "assets").is_dir() else root / "app86"
        cases_dir = root / "public"
        figures = tuple(assets / "www" / f"Fig{i}.svg" for i in range(1, 5))

    return Bundle(
        {k: case(k, load(cases_dir / f"{k}.json")) for k in KEYS},
        load(assets / "wang_seeds.json"),
        load(assets / "evidence.json"),
        load(assets / "summary.json"),
        tuple(p.read_bytes() for p in figures),
        bundled=bundled,
    )


# Validation shared by both profiles.
@dataclass(frozen=True)
class Pair:
    reference: float
    model: float
    mean: float
    rel: float
    wins: int
    n: int
    best: float
    worst: float

    def validate(self, x, y, n):
        if (
            not all(isfinite(v) for v in vars(self).values())
            or abs(self.reference - x) > 0.00000051
            or abs(self.model - y) > 0.00000051
            or self.n != n
            or min(self.model, self.reference) <= 0
            or type(self.wins) is not int
            or not 0 <= self.wins <= n
            or abs(self.mean - (x - y)) > 0.0000011
            or abs(100 * (1 - self.model / self.reference) - self.rel) > 0.003
            or not self.worst <= self.mean <= self.best
        ):
            raise ValueError("Unexpected comparison or inconsistent frozen summary")
        return self
