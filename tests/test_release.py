"""Checks against the committed research replay, independent of test fixtures."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from immunostate.data import KEYS, read_bundle
from immunostate.offline import render
from immunostate.pages import build
from immunostate.views import page


def payload(document, key):
    return json.loads(document.split(f'id="{key}">', 1)[1].split("</script>", 1)[0])


class ReleaseTests(unittest.TestCase):
    def test_packaged_replay(self):
        replay = read_bundle()
        self.assertTrue(replay.bundled)
        self.assertEqual(set(replay.cases), set(KEYS))
        self.assertEqual(len(replay.seeds), 6)
        self.assertEqual(sum(len(v["grids"]) for v in replay.cases.values()), 78)
        self.assertEqual(replay.cases["W06"]["base"]["n"], 12051)
        self.assertEqual(replay.cases["W06"]["target"]["n"], 7273)
        self.assertAlmostEqual(replay.cases["W06"]["scores"]["table"], 0.032702, places=6)
        self.assertAlmostEqual(replay.cases["S01"]["scores"]["RI"], 0.059175, places=6)
        hold = replay.evidence["hold"]
        for key, name in (("F", "primary"), ("RI", "secondary")):
            rows = [v["scores"] for k, v in replay.cases.items() if k.startswith("S")]
            self.assertEqual(sum(v[key] < v["RO"] for v in rows), hold[name]["wins"])
            relative = 100 * (1 - sum(v[key] for v in rows) / sum(v["RO"] for v in rows))
            self.assertAlmostEqual(relative, hold[name]["rel"], places=8)
        for seed_idx, seed in enumerate(("42", "123", "2026")):
            rows = [item[seed] for item in replay.seeds.values()]
            for tag, ref, method in (
                ("STmask", "rna", "mask"),
                ("STcontent", "mask", "table"),
                ("STtotal", "rna", "table"),
            ):
                value = 100 * (1 - sum(r[method] for r in rows) / sum(r[ref] for r in rows))
                self.assertAlmostEqual(value, replay.evidence["wang"][tag][seed_idx]["rel"], places=8)

    def test_same_evidence_in_both_modes(self):
        replay = read_bundle()
        web, html = page(replay), render(replay)
        self.assertEqual(payload(web, "resultsLocal"), payload(html, "resultsLocal"))
        initial = payload(web, "bank")
        for key, row in payload(html, "bank").items():
            self.assertEqual(set(initial[key]), {"day", "key", "base"})
            self.assertEqual(initial[key]["base"], row["base"])
            self.assertEqual(row["scores"], replay.followup(key)["scores"])
        for doc in (web, html):
            self.assertIn("GSE271896", doc)
            self.assertIn("GSE175524", doc)
            self.assertNotIn("合成示例", doc)
            self.assertNotIn('value="live"', doc)

    def test_pages_only_exports_default_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "site"
            self.assertEqual(build(folder).read_bytes(), render(read_bundle()).encode())
            self.assertEqual([p.name for p in folder.iterdir()], ["index.html"])
            with self.assertRaises(ValueError):
                build(folder)

    def test_pages_rejects_external_bundle(self):
        from dataclasses import replace

        external = replace(read_bundle(), bundled=False)
        with tempfile.TemporaryDirectory() as tmp, patch(
            "immunostate.pages.read_bundle", return_value=external
        ):
            with self.assertRaises(ValueError):
                build(Path(tmp))
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_no_extra_replay_payload(self):
        root = Path(__file__).resolve().parents[1] / "immunostate" / "replay"
        allowed = {"evidence.json", "summary.json", "wang_seeds.json"}
        allowed.update(f"cases/{key}.json" for key in KEYS)
        allowed.update(f"Fig{i}.svg" for i in range(2, 5))
        actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        self.assertEqual(actual, allowed)
        for key in KEYS:
            row = json.loads((root / "cases" / f"{key}.json").read_bytes())
            self.assertEqual(set(row), {"key", "day", "base", "target", "scores", "grids"})
            for grid in (row["base"], row["target"], *row["grids"].values()):
                self.assertEqual(set(grid), {"n", "bins", "edge"})
