"""Create development-only folds from a local JSON roster of donor aliases."""
import argparse
import json
from pathlib import Path

from .data import split


def grouped(roster):
    """Hold out one baseline batch and purge all contacts with either visit."""
    for visits in roster.values():
        if (not isinstance(visits, list) or len(visits) != 2
                or not all(isinstance(x, str) and x.strip() for x in visits)):
            raise ValueError("Expected a pair of D0 and D90 batch aliases")
    for batch in sorted({v[0] for v in roster.values()}):
        test = [k for k, v in roster.items() if v[0] == batch]
        contacts = {b for k in test for b in roster[k]}
        train = [k for k, v in roster.items() if contacts.isdisjoint(v)]
        yield dict(train=train, test=test)


def leave_one_out(donors):
    for donor in donors:
        yield dict(train=[k for k in donors if k != donor], test=[donor])


def generate(cohort, roster, output):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate donor")
        return dict(pairs)

    entries = json.loads(roster.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not entries or not isinstance(entries, dict if cohort == "sound" else list):
        raise ValueError("Expected Sound Life batch map or Wang alias list")
    aliases = [k.casefold() for k in entries]
    if len(set(aliases)) != len(aliases):
        raise ValueError("Duplicate donor")
    folds = grouped(entries) if cohort == "sound" else leave_one_out(entries)
    output.mkdir(parents=True, exist_ok=False)
    for i, spec in enumerate(folds):
        path = output / f"fold_{i:02d}.json"
        with path.open("x", encoding="utf-8") as f:
            json.dump(spec, f)
        train, test = split(path)
        print(f"{path.name}: train={len(train)}, test={len(test)}, "
              f"excluded={len(entries)-len(train)-len(test)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("sound", "wang"))
    parser.add_argument("roster", type=Path)
    parser.add_argument("output", type=Path)
    generate(**vars(parser.parse_args()))
