"""CPU integration tests. All inputs are generated inside a temporary folder."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from scipy.spatial.distance import cdist, pdist
import torch

from . import data, preprocess as pp
from .evaluate import evaluate
from .loss import score
from .model import ImmunoSTATE
from .predict import predict
from .prepare import non_ig, pack, paired_features
from .train import fit


def fixture(root, donor, day, seed, wang):
    rng = np.random.default_rng(seed)
    n = 72 + seed + day % 8
    names = list(pp.MARKERS) + [f"gene{k}" for k in range(2040)]
    counts = rng.poisson(1, size=(n, len(names)))
    counts[:, :8] = 0
    counts[0::4, :2] = 1
    counts[1::4, 2:4] = 1
    counts[2::4, 6] = 1
    bcr = None
    if wang and day == 0:
        paired = np.arange(n) % 3 != 0
        families = np.tile(["IGHV1", "IGHJ2", "IGKV1", "IGKJ2"], (n, 1))
        families[1::4, 0] = "IGHV2" if donor != "held" else "IGHV9"
        lengths = rng.integers(8, 20, size=(n, 2))
        families[~paired], lengths[~paired] = "", -1
        bcr = dict(paired=paired, families=families, cdr3_lengths=lengths)
    pack(root, donor, day, counts, names, names, bcr=bcr)


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_sound(self):
        self.run_fold("sound", 90, {"RI", "RO", "AO", "F", "OR", "ridge", "copyR"})

    def test_wang(self):
        self.run_fold("wang", 7, {"rna", "mask", "table", "copy",
                                   "ridge_rna", "ridge_mask", "ridge_table"})

    def run_fold(self, cohort, day, expected):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            fold, model = root/"fold.json", root/"fit.pt"
            train = ["a", "b", "c"]
            fold.write_text(json.dumps(dict(train=train, test=["held"])), encoding="utf-8")
            for seed, donor in enumerate(train):
                for visit in (0, day):
                    fixture(root, donor, visit, seed, cohort == "wang")
            # Neither test visit exists during training.
            fit(cohort, root, fold, model, epochs=1)
            with self.assertRaises(ValueError):
                predict(model, root, "a")
            fixture(root, "held", 0, 4, cohort == "wang")
            clouds = predict(model, root, "held")
            self.assertEqual(set(clouds), expected)
            for k, values in clouds.items():
                self.assertEqual(values.shape, (152 if k in ("F", "OR") else 76, 50))
            if cohort == "sound":
                np.testing.assert_array_equal(clouds["F"][:76], clouds["RI"])
                np.testing.assert_array_equal(clouds["F"][76:], clouds["ridge"])
            fixture(root, "held", day, 4, cohort == "wang")
            scores = evaluate(model, root, "held")
            self.assertEqual(set(scores), expected)
            self.assertTrue(np.isfinite(list(scores.values())).all())
            _, panel, _ = data.sample(root, "held", 0)
            with self.assertRaises(ValueError):
                data.sample(root, "held", 0, (panel[0][::-1], panel[1]))

    def test_batch_contacts(self):
        from .splits import grouped, leave_one_out
        roster = {"a": ["a", "b"], "b": ["a", "c"], "c": ["b", "d"],
                  "d": ["e", "f"], "e": ["g", "h"], "f": ["i", "c"]}
        first = next(grouped(roster))
        self.assertEqual(first, dict(train=["d", "e"], test=["a", "b"]))
        self.assertEqual(len(list(leave_one_out(list(roster)))), 6)

    def test_overlapping_split(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/"fold.json"
            path.write_text('{"train":["a","b"],"test":["a"]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                data.split(path)

    def test_missing_receptor_and_permutation(self):
        torch.manual_seed(42)
        net = ImmunoSTATE(6).eval()
        x, m, t = torch.randn(18, 50), torch.zeros(18, 1), torch.randn(18, 6)
        m[::2] = 1
        with torch.inference_mode():
            original = net(x, m, t)
            torch.testing.assert_close(original, net(x, m, t*m))
            idx = torch.randperm(len(m))
            torch.testing.assert_close(original[idx], net(x[idx], m[idx], t[idx]))

    def test_distances(self):
        rng = np.random.default_rng(9)
        x, y = rng.normal(size=(17, 4)), rng.normal(size=(13, 4))
        v = 2*cdist(x, y).mean()-cdist(x, x).mean()-cdist(y, y).mean()
        self.assertAlmostEqual(score(x, y, 1.0, block=5), v)
        for z in (x, x[:12]):
            self.assertAlmostEqual(pp.median_distance([z], "cpu", block=5), np.median(pdist(z)))

    def test_bcr_join_and_exclusion(self):
        keep = non_ig(["a", "b", "c"], {"a": "IG_V_gene", "b": "", "c": ""},
                      {"b": "immunoglobulin gene"})
        self.assertEqual(keep.tolist(), [False, False, True])
        rows = [dict(barcode="aligned", chain=c, is_cell=True, productive=True,
                     full_length=True, high_confidence=True, v_gene=c+"V1-2",
                     j_gene=c+"J3", cdr3="AAAA") for c in ("IGK", "IGH")]
        b = paired_features(["absent", "aligned"], rows)
        self.assertEqual(b["paired"].tolist(), [False, True])
        self.assertEqual(b["families"][1].tolist(), ["IGHV1", "IGHJ3", "IGKV1", "IGKJ3"])
        self.assertFalse(paired_features(["aligned"], rows+rows)["paired"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
