"""Make the header's black swan: one swan outline, packed with smaller copies of itself.

Run once (needs numpy and matplotlib):  python tools/make_swan.py
Writes tools/swan.json (the outline path and the packed copies), which build_cards.py reads.
Seeded, so the same swan comes out every time.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MPath

HERE = Path(__file__).resolve().parent

# A black swan swimming to the left, in a 200 x 150 box (y down), built from four parts:
# body with curled wing feathers, a tapering S-shaped neck, a small head and a beak.
W, H = 200, 150


def bez(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def parts() -> list[np.ndarray]:
    body = np.vstack([
        bez((44, 114), (48, 98), (68, 90), (92, 95)),          # chest up to the back
        bez((92, 96), (112, 80), (140, 74), (158, 80)),        # raised wing
        np.array([(163, 68), (168, 82), (176, 70), (179, 86), (189, 78), (188, 94), (198, 92)]),  # curled feathers
        bez((198, 92), (194, 110), (182, 124), (162, 130)),    # tail
        bez((162, 130), (128, 142), (84, 142), (58, 132)),     # waterline
        bez((58, 132), (46, 126), (41, 119), (44, 112)),       # front
    ])
    c = bez((33, 30), (54, 48), (14, 80), (58, 112), 60)       # neck centre line: back, forward, back
    d = np.gradient(c, axis=0)
    nrm = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
    half = np.linspace(4.0, 9.5, len(c))[:, None]               # thin under the head, thick at the chest
    neck = np.vstack([c + half * nrm, (c - half * nrm)[::-1]])
    a = np.linspace(0, 2 * np.pi, 48)
    head = np.c_[31 + 9.5 * np.cos(a), 26 + 7 * np.sin(a)]
    beak = np.array([(24, 21), (11, 31), (13, 33), (26, 30)])
    return [body, neck, head, beak]


def clockwise(q: np.ndarray) -> np.ndarray:
    """Give every part the same winding, so overlaps fill instead of cancelling (nonzero rule)."""
    area = 0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
    return q if area > 0 else q[::-1]


def svg_path() -> str:
    return "".join("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in clockwise(q)) + "Z" for q in parts())


def polygon() -> list[np.ndarray]:
    return parts()


def pack(seed: int = 7, res: float = 0.4, scales=None, tries: int = 25000):
    """Greedy packing of scaled copies inside the outline, largest first, on a raster grid."""
    polys = polygon()
    inside = lambda pts, scale=1.0, radius=0.0: np.any([MPath(q * scale).contains_points(pts, radius=radius) for q in polys], axis=0)
    xs = np.arange(0, W, res) + res / 2
    ys = np.arange(0, H, res) + res / 2
    gx, gy = np.meshgrid(xs, ys)
    cells = np.c_[gx.ravel(), gy.ravel()]
    free = inside(cells, radius=-1.0).reshape(gy.shape)      # a thin margin inside the outline
    # the copy's own mask at each scale, in grid cells
    rng = np.random.default_rng(seed)
    scales = scales or [round(0.30 * 0.8 ** i, 4) for i in range(14)]   # 0.30 down to about 0.017
    placed = []
    for s in scales:
        w, h = int(np.ceil(W * s / res)), int(np.ceil(H * s / res))
        lx = (np.arange(w) + 0.5) * res
        ly = (np.arange(h) + 0.5) * res
        mx, my = np.meshgrid(lx, ly)
        mask = inside(np.c_[mx.ravel(), my.ravel()], s, 0.6).reshape(my.shape)
        pad = np.zeros((h + 2, w + 2), dtype=bool)                  # one cell of air around each copy
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                pad[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] |= mask
        ok_rows, ok_cols = np.nonzero(free)
        if len(ok_rows) == 0:
            break
        for _ in range(tries):
            k = rng.integers(len(ok_rows))
            r0, c0 = ok_rows[k] - 1, ok_cols[k] - 1
            if r0 < 0 or c0 < 0 or r0 + h + 2 > free.shape[0] or c0 + w + 2 > free.shape[1]:
                continue
            window = free[r0:r0 + h + 2, c0:c0 + w + 2]
            if np.all(window[pad]):
                window[pad] = False
                placed.append((round((c0 + 1) * res, 2), round((r0 + 1) * res, 2), s))
    return placed


def main():
    placed = pack()
    out = {"viewbox": [W, H], "path": svg_path(), "copies": placed}
    (HERE / "swan.json").write_text(json.dumps(out, indent=0), encoding="utf-8")
    print(f"{len(placed)} copies; by scale:", {s: sum(1 for p in placed if p[2] == s) for s in sorted({p[2] for p in placed}, reverse=True)})


if __name__ == "__main__":
    main()
