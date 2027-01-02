"""Parse public metadata locally. No individual roster is shipped."""
import csv
import gzip
import hashlib
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse
from collections import defaultdict

SERIES = {"sound": "GSE271896", "wang": "GSE175524"}
DIGEST = {
    "sound": "aba206528d774a002ec78a6ba884619d7a81245a5155a26910efbd34466f9249",
    "wang": "df3c95f7f56e3fd3892672e5ad4a428f64152c0c6d3897b8b12dc98d20a074d8",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def metadata(path):
    fields = {}
    with gzip.open(path, "rt", encoding="utf-8-sig") as f:
        for row in csv.reader(f, delimiter="\t"):
            if not row or not row[0].startswith("!Sample_"):
                continue
            key = row[0][8:]
            if key == "characteristics_ch1":
                key = row[1].partition(": ")[0]
                fields[key] = [s.partition(": ")[2] for s in row[1:]]
            elif key in ("title", "geo_accession", "supplementary_file_1", "relation"):
                fields.setdefault(key, row[1:])
    n = len(fields["geo_accession"])
    require(len(set(fields["geo_accession"])) == n > 0 and
            all(len(v) == n for v in fields.values()), "Malformed series matrix")
    return [dict(zip(fields, values)) for values in zip(*fields.values())]


def filename(r):
    u = urlparse(r["supplementary_file_1"])
    name = Path(u.path).name
    require(u.hostname == "ftp.ncbi.nlm.nih.gov" and name.startswith(r["geo_accession"]+"_")
            and name.endswith((".h5", ".tar.gz")), "Unexpected GEO file name")
    return name


def wang(rows):
    records = {}
    for r in rows:
        key, assay = r["title"].split()
        person, day = key.rsplit("-", 1)
        tag = {"[ssRNA-Seq]": "rna", "[ssBCR-Seq]": "bcr"}[assay]
        pair = records.setdefault((person, int(day)), {})
        require(tag not in pair, "Repeated assay")
        pair[tag] = r
    # Ordinals refer to the lexicographically sorted public RNA accessions.
    # Preserve the frozen QC seed schedule and the fold order independently.
    visits = sorted(records, key=lambda pair: records[pair]["rna"]["geo_accession"])
    require(len(visits) == 12, "Expected twelve paired libraries")
    order = [4, 5, 9, 11, 1, 7, 3, 0, 2, 6, 8, 10]
    people = [visits[i][0] for i in (6, 0, 4, 8, 2, 10)]
    require(len(set(people)) == 6, "Wang roster changed")
    out = []
    for position, ordinal in enumerate(order, 194):
        p, day = visits[ordinal]
        a, b = (records[p, day][k] for k in ("rna", "bcr"))
        require(a["relation"] == b["relation"] and day in (0, 7), "Unmatched BioSample")
        out.append(dict(alias=f"p{people.index(p):02}", day=day, rna=filename(a),
                        bcr=filename(b) if day == 0 else None, seed=420000+position*1000))
    aliases = sorted({r["alias"] for r in out})
    folds = [dict(train=[a for a in aliases if a != k], test=[k]) for k in aliases]
    return out, folds, {}


def partition(entries):
    # D7 participates in technical contact checks, never in the model inputs.
    batches = {p: set(v["batches"]) for p, v in entries.items()}
    people = set(entries)
    same = {p for p in people if entries[p]["same"]}
    female = {p for p in people if entries[p]["sex"] == "Female"}

    def contacts(group):
        seen = set.union(*(batches[p] for p in group))
        return {p for p in people if batches[p] & seen}

    left, components = people.copy(), []
    while left:
        group = {min(left)}
        while contacts(group) != group:
            group = contacts(group)
        components.append(group)
        left -= group
    require(len(components) <= 24, "Unexpected number of technical groups")

    def gap(group, subset):
        return abs(len(group & subset)*53 - len((people-group) & subset)*12)

    candidates = []
    for size in range(1, min(12, len(components))+1):
        for selected in combinations(components, size):
            h = set.union(*selected)
            if len(h) == 12 and all(len({(p[:3], entries[p]["sex"]) for p in side}) == 4
                                    for side in (h, people-h)):
                candidates.append(((gap(h, same), gap(h, female)), h))
    require(len(candidates) == 7, "Unexpected holdout options")
    best = min(cost for cost, _ in candidates)
    hold, = [h for cost, h in candidates if cost == best]
    dev = people - hold
    require(len(dev) == 53 and len(dev & same) == 16, "Development roster changed")
    alias = {p: f"p{i:02}" for i, p in enumerate(sorted(people))}

    def fold(train, test):
        return dict(train=sorted(alias[p] for p in train), test=sorted(alias[p] for p in test))

    folds = []
    for label in sorted({entries[p]["batches"][0] for p in dev}):
        test = {p for p in dev if entries[p]["batches"][0] == label}
        folds.append(fold(dev-contacts(test), test))
    require(len(folds) == 20 and sum(len(r["train"]) for r in folds) == 869,
            "Unexpected batch exclusions")
    return alias, folds, dict(holdout=fold(dev, hold), same=sorted(alias[p] for p in same))


def sound(rows):
    visits = defaultdict(dict)
    for r in rows:
        v = r["visit"]
        if " Day " not in v or r["title"].split(" ", 1)[1] != v:
            continue
        subject = visits[r["subject id"]]
        require(v not in subject, "Duplicate visit")
        subject[v] = r
    complete = {p: t for p, t in visits.items() if len(t) == 9}
    require(len(complete) == 80, "Unexpected complete visit roster")
    entries, index = {}, 0
    for p, t in sorted(complete.items()):
        a, b, c = [t[f"Flu Year 1 Day {d}"] for d in (0, 7, 90)]
        start, early, end = [int(r["days since_first_visit"]) for r in (a, b, c)]
        doses = [a[f"covid vax_dose_{i}_relative_to_first_visit_(days)"] for i in (1, 2)]
        if not 75 <= end-start <= 115 or any(
                d != "NA" and start-30 <= int(d) <= end for d in doses):
            continue
        active = [a, b, c] if 5 <= early-start <= 10 else [a, c]
        batches = [r["batch id"] for r in active]
        entries[p] = dict(sex=a["Sex"], batches=batches, same=batches[0] == batches[-1],
                          rows=[dict(day=day, rna=filename(r), bcr=None, seed=420000+1000*i)
                                for day, r, i in [(0, a, index), (90, c, index+len(active)-1)]])
        index += len(active)
    require(index == 194 and len(entries) == 65, "Eligibility changed")
    aliases, folds, extra = partition(entries)
    out = [dict(alias=aliases[p], **r) for p, v in entries.items() for r in v["rows"]]
    return out, folds, extra


def design(root, cohort):
    rows = metadata(root / (SERIES[cohort]+"_series_matrix.txt.gz"))
    return (sound if cohort == "sound" else wang)(rows)


def check_files(root, cohort, records):
    files = [r[k] for r in records for k in ("rna", "bcr") if r[k]]
    hashes = []
    for name in files:
        with (root/name).open("rb") as f:
            hashes.append(hashlib.file_digest(f, "sha256").hexdigest())
    require(len(set(hashes)) == len(files) and
            hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest() == DIGEST[cohort],
            "Public download mismatch. Check the GEO release and file integrity.")
