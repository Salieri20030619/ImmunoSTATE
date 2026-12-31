import hashlib
import json
import math
import struct
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from immunostate.data import KEYS, METHODS, SEEDS, case, read_bundle, valid_grid, valid_scores
from immunostate.live import connect, decode
from tests.fixtures import example
from immunostate.offline import export, render
from immunostate.online import Playback
from immunostate.views import json_script, page


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = read_bundle()

    def test_full_case_matrix(self):
        bundle = self.bundle
        self.assertEqual(len(bundle.cases), 18)
        self.assertEqual(sum(len(r["grids"]) for r in bundle.cases.values()), 78)
        for key, row in bundle.cases.items():
            self.assertEqual(case(key, row), row)
            self.assertEqual(set(row["grids"]), set(METHODS[key[0]]))
            if key.startswith("W"):
                self.assertEqual(set(bundle.seeds[key]), set(SEEDS))
                self.assertEqual(row["scores"], bundle.seeds[key]["42"])

    def test_fixture_repeatability(self):
        self.assertEqual(example(), example())
        self.assertNotEqual(example().cases, self.bundle.cases)

    def test_reject_malformed_case(self):
        row = deepcopy(self.bundle.cases["S01"])
        row["grids"]["F"] = row["base"]
        with self.assertRaises(ValueError):
            case("S01", row)
        with self.assertRaises(ValueError):
            case("../S01", row)
        with self.assertRaises(ValueError):
            valid_grid({**row["base"], "n": row["base"]["n"] + 1})
        with self.assertRaises(ValueError):
            valid_scores("S01", {**row["scores"], "RO": math.nan})

    def test_private_path_failure_is_not_a_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                read_bundle(Path(tmp) / "missing")

    def test_script_data_is_escaped(self):
        value = {"wrong": "</script><b>&"}
        text = json_script("example", value)
        self.assertEqual(text.count("</script>"), 1)
        self.assertEqual(json.loads(text.split(">", 1)[1].split("</script>")[0]), value)

    def test_offline_artifact(self):
        doc = render(self.bundle)
        self.assertNotIn("合成示例", doc)
        self.assertIn("GSE271896",doc)
        self.assertIn("GSE175524",doc)
        self.assertIn("default-src 'none'", doc)
        self.assertNotIn('<option value="live">', doc)
        self.assertNotIn("<script src=", doc)
        self.assertEqual(doc.count("data:image/svg+xml;base64,"), 4)
        data = json.loads(doc.split('id="bank">')[1].split("</script>")[0])
        self.assertEqual(data, self.bundle.initial(True))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "demo.html"
            self.assertEqual(export(self.bundle, p).read_bytes(), doc.encode())
            with self.assertRaises(FileExistsError):
                export(self.bundle, p)

    def test_private_export_requires_consent(self):
        from dataclasses import replace

        private = replace(self.bundle, bundled=False)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export(private, Path(tmp) / "secret.html")
        with self.assertRaises(ValueError):
            export(private, Path(__file__).parent / "secret.html", allow_private=True)

    def test_server_initial_payload(self):
        doc = page(self.bundle)
        initial = json.loads(doc.split('id="bank">')[1].split("</script>")[0])
        self.assertEqual(set(initial), set(KEYS))
        self.assertTrue(all(set(v) == {"day", "key", "base"} for v in initial.values()))
        with self.assertRaises(ValueError):
            connect(self.bundle, None, None)

    def test_private_server_adapter(self):
        fixture = example()
        # Construct an external bundle from fixtures, never from research files.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            public = root / "public"
            assets = root / "assets"
            public.mkdir()
            (assets / "www").mkdir(parents=True)
            for k, v in fixture.cases.items():
                (public / (k + ".json")).write_text(json.dumps(v), encoding="utf8")
            for name, v in [
                ("summary", fixture.summary),
                ("evidence", fixture.evidence),
                ("wang_seeds", fixture.seeds),
            ]:
                (assets / (name + ".json")).write_text(json.dumps(v), encoding="utf8")
            for i, b in enumerate(fixture.figures, 1):
                (assets / "www" / f"Fig{i}.svg").write_bytes(b)
            private = read_bundle(root)
            self.assertFalse(private.bundled)
            self.assertEqual(private.cases, fixture.cases)
            self.assertIn('value="live"', page(private, live=True))

    def test_binary_response_contract(self):
        for group, blocks in [("W", 3), ("S", 9)]:
            raw = struct.pack("<50d", 1.0, -2.0, *([0.0] * 48)) * blocks
            info = dict(
                n=1, std=[1.0, 1.0], names=METHODS[group], digest=hashlib.blake2b(raw).hexdigest()
            )
            shown = decode(group + "01", raw, info)
            self.assertEqual(set(shown), set(METHODS[group]))
            for k, v in shown.items():
                self.assertEqual(sum(v["bins"]), 2 if k == "F" else 1)
            with self.assertRaises(ValueError):
                decode(group + "01", raw[:-1], info)


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_reveal_is_session_local(self):
        bundle = read_bundle()
        a, b = Playback(bundle), Playback(bundle)
        command = dict(key="W06", id=3, action="play")
        reveal = dict(command, action="reveal")
        self.assertIsNone(await a.handle(reveal))
        pred = await a.handle(command)
        self.assertIn("grids", pred)
        self.assertNotIn("target", pred)
        self.assertNotIn("scores", pred)
        self.assertIsNone(await a.handle(dict(reveal, key="S01")))
        self.assertIsNone(await a.handle(dict(reveal, id=4)))
        self.assertIsNone(await b.handle(reveal))
        self.assertEqual((await a.handle(reveal))["seedScores"], bundle.seeds["W06"])
        await a.handle(dict(command, key="S01", id=4))
        self.assertIsNone(await a.handle(reveal))

    async def test_disabled_or_unknown_actions(self):
        state = Playback(read_bundle())
        for request in [
            None,
            {},
            dict(key="W07", id=3, action="play"),
            dict(key="W01", id=True, action="play"),
            dict(key="S01", id=2, action="train"),
        ]:
            self.assertIsNone(await state.handle(request))
        self.assertTrue((await state.handle(dict(key="S01", id=2, action="live")))["error"])
        self.assertIsNone(await state.handle(dict(key="S01", id=2, action="reveal")))

    async def test_live_callback_only_receives_key(self):
        seen = []

        def fake(key):
            seen.append(key)
            return dict(grids={}, seconds=0.01, target="untrusted")

        result = await Playback(read_bundle(), fake).handle(dict(key="S01", id=2, action="live"))
        self.assertNotIn("target", result)
        self.assertEqual(seen, ["S01"])


if __name__ == "__main__":
    unittest.main()
