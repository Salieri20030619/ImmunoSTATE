"""Read-only client for the existing local inference service (optional)."""

import hashlib
import math
import socket
import struct
import time
from pathlib import Path
from .data import KEYS, METHODS, load, valid_grid

# The service returns contiguous little-endian rows of 50 doubles.
ROW = struct.Struct("<dd384x")
ORDER = {"S": ("F", "RO", "RI", "ridge", "AO", "copyR", "OR"), "W": ("rna", "mask", "table")}


def grid(buf, std):
    if (
        len(buf) == 0
        or len(buf) % ROW.size
        or len(std) != 2
        or not all(math.isfinite(v) and v > 0 for v in std)
    ):
        raise ValueError("Invalid coordinates or scales")
    counts = [0] * 2304
    edge = 0
    for x, y in ROW.iter_unpack(buf):
        a, b = x / std[0], y / std[1]
        edge += int(abs(a) >= 5 or abs(b) >= 5)
        u, v = [max(0, min(47, math.floor((r + 5) * 4.8))) for r in (a, b)]
        counts[u + 48 * v] += 1
    return valid_grid(dict(n=len(buf) // ROW.size, bins=counts, edge=edge))


def decode(key, raw, info):
    if hashlib.blake2b(raw).hexdigest() != info["digest"]:
        raise ValueError("Prediction differs from the reference")
    if set(info["names"]) != set(METHODS[key[0]]):
        raise ValueError("Unexpected method list")
    offset = 0
    out = {}
    for name in ORDER[key[0]]:
        size = info["n"] * ROW.size * (2 if name in ("F", "OR") else 1)
        end = offset + size
        if end > len(raw):
            raise ValueError("Truncated response")
        if name in info["names"]:
            out[name] = grid(memoryview(raw)[offset:end], info["std"])
        offset = end
    if offset != len(raw):
        raise ValueError("Unexpected response length")
    return out


def connect(bundle, root, endpoint):
    if bundle.synthetic or not hasattr(socket, "AF_UNIX"):
        raise ValueError("Use a private data bundle and a Unix socket")
    reference = load(Path(root) / "qa" / "expected.json")
    path = Path(endpoint).resolve(strict=True)
    if not path.is_socket():
        raise ValueError("Expected a running local prediction service")
    if set(reference) != set(KEYS) or any(
        reference[k]["n"] != bundle.cases[k]["base"]["n"] for k in KEYS
    ):
        raise ValueError("Model and replay case lists differ")

    def predict(key):
        if key not in KEYS:
            raise ValueError("Unknown case")
        start = time.monotonic()
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(180)
            sock.connect(str(path))
            sock.sendall(key.encode("ascii"))
            sock.shutdown(socket.SHUT_WR)
            with sock.makefile("rb") as stream:
                raw = stream.read(72_000_001)
        if len(raw) > 72_000_000:
            raise ValueError("Oversized response")
        return dict(
            seconds=round(time.monotonic() - start, 2), grids=decode(key, raw, reference[key])
        )

    return predict
