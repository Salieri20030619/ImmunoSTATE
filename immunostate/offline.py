"""Build a self-contained replay document without importing Shiny."""

from pathlib import Path
from .views import assets, page


def render(bundle):
    css, js = assets(bundle)
    body = page(bundle, offline=True)
    title = "合成示例" if bundle.synthetic else "供体回放"
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'unsafe-inline'">
<title>ImmunoSTATE | {title}</title>
<style>{css}</style></head><body>{body}<script>{js}</script></body></html>"""


def export(bundle, path, *, allow_private=False):
    path = Path(path).resolve()
    if path.suffix.lower() != ".html":
        raise ValueError("Use a .html destination")
    if not bundle.synthetic:
        if not allow_private:
            raise ValueError(
                "A private HTML contains follow-up data. Pass --allow-private-export explicitly."
            )
        if path.is_relative_to(Path(__file__).resolve().parents[1]):
            raise ValueError("Store private replays outside this repository")
    payload = render(bundle).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(payload)
    return path
