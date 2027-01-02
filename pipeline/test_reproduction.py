"""Public workflow regression tests. All donors and scores here are artificial."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from core.test_pipeline import fixture
from .controls import permutation
from .geo import check_files
from .report import report, collect
from .run import run, SEEDS


class Reproduction(unittest.TestCase):
    def test_fold_end_to_end(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            fold = dict(train=["a", "b"], test=["held"])
            (work/"study.json").write_text(json.dumps(dict(cohort="wang", folds=[fold])),
                                           encoding="utf-8")
            for i, donor in enumerate(["a", "b", "held"]):
                for day in [0, 7]:
                    fixture(work/"counts", donor, day, i, True)
            run(work, device="cpu")
            root = work/"development"/"fold_00"
            rows = json.loads((root/"scores.json").read_bytes())
            self.assertEqual([r["seed"] for r in rows], list(SEEDS))
            for seed in SEEDS:
                self.assertTrue((root/f"seed_{seed}.pt").is_file())
                with np.load(root/f"{seed}_held.npz", allow_pickle=False) as f:
                    self.assertEqual(f["table"].shape, (74, 50))
            with self.assertRaisesRegex(ValueError, "fold count"):
                collect(work, "development")

    def test_wrong_download(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/"example").write_bytes(b"incomplete")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                check_files(d, "wang", [dict(rna="example", bcr=None)])

    def test_shuffle_preserves_strata_and_missing_rows(self):
        group = np.repeat(np.arange(4), 4)
        mask = (np.arange(16) % 4 > 0).reshape(-1, 1)
        row = (None, mask, np.arange(16))
        order = permutation(row, group, np.random.default_rng(42))[2]
        np.testing.assert_array_equal(group[order], group)
        np.testing.assert_array_equal(np.sort(order), row[2])
        np.testing.assert_array_equal(order == row[2], ~mask[:, 0])

    def test_seed_aggregation_and_duplicates(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            keys = [f"d{k}" for k in range(6)]
            folds = [dict(train=[v for v in keys if v != k], test=[k]) for k in keys]
            (d/"study.json").write_text(json.dumps(dict(cohort="wang", folds=folds)),
                                        encoding="utf-8")
            for i, fold in enumerate(folds):
                p = d/"development"/f"fold_{i:02}"
                p.mkdir(parents=True)
                (p/"fold.json").write_text(json.dumps(fold), encoding="utf-8")
                rows = []
                for seed, baseline in zip(SEEDS, [1.0, 2.0, 4.0]):
                    scores = dict(rna=baseline, mask=1, table=1, ridge_table=1,
                                  ridge_mask=1, ridge_rna=1, copy=1)
                    rows.append(dict(donor=keys[i], fold=i, seed=seed, scores=scores))
                (p/"scores.json").write_text(json.dumps(rows), encoding="utf-8")
            result = report(d, "development")
            mask, = [r for r in result if r["method"] == "mask" and r["seed"] == "mean"]
            self.assertAlmostEqual(mask["mean_seed_pct"], (0+50+75)/3)
            self.assertEqual(mask["n"], 6)
            (p/"scores.json").write_text(json.dumps(rows+[rows[0]]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicated"):
                report(d, "development")


if __name__ == "__main__":
    unittest.main(verbosity=2)
