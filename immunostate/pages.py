"""Build a self-contained GitHub Pages site from packaged replay assets only."""
import json
from pathlib import Path

from .data import KEYS, SEEDS, read_bundle
from .offline import render


def build(directory):
    directory = Path(directory)
    if directory.is_symlink() or (directory.exists() and any(directory.iterdir())):
        raise ValueError("Expected a new or empty site directory")

    bundle = read_bundle()
    document = render(bundle)
    payload = json.loads(document.split('id="bank">', 1)[1].split("</script>", 1)[0])
    if not bundle.bundled or set(payload) != set(KEYS):
        raise ValueError("Only packaged replays can be deployed")
    for key, row in payload.items():
        expected = {"key", "day", "base", "target", "grids", "scores"}
        if key.startswith("W"):
            expected.add("seedScores")
            if set(row["seedScores"]) != set(SEEDS):
                raise ValueError("Incomplete seed results")
        if set(row) != expected:
            raise ValueError("Unexpected case fields")
    if '<option value="live">' in document or 'data-source="bundled"' not in document:
        raise ValueError("Unexpected site profile")
    if document.count("data:image/svg+xml;base64,") != 4:
        raise ValueError("Expected all four embedded figures")

    directory.mkdir(parents=True, exist_ok=True)
    output = directory / "index.html"
    with output.open("xb") as stream:
        stream.write(document.encode("utf-8"))
    return output


if __name__ == "__main__":
    print(build("_site"))
