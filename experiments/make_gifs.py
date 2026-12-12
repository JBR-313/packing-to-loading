"""Render the two README demo GIFs with matplotlib + Pillow (no browser or ffmpeg).

    python -m experiments.make_gifs

Uses the same frame data as the website animations (landing_boxes, panel_states), so the
GIFs show exactly what the interactive pages show. Writes docs/demo/*.gif.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

from experiments import config as cfg  # noqa: E402
from experiments.exp_c import make_instance, order_items  # noqa: E402
from packing.threed import box_recommend, extreme_point, naive  # noqa: E402
from packing.viz.animate3d import landing_boxes  # noqa: E402
from packing.viz.animate_boxes import panel_states  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "demo"
CMAP = plt.get_cmap("Blues")  # not red: red marks the item that does not fit


def _faces(x, y, z, w, d, h):
    X, Y, Z = x + w, y + d, z + h
    return [[(x, y, z), (X, y, z), (X, Y, z), (x, Y, z)], [(x, y, Z), (X, y, Z), (X, Y, Z), (x, Y, Z)],
            [(x, y, z), (X, y, z), (X, y, Z), (x, y, Z)], [(x, Y, z), (X, Y, z), (X, Y, Z), (x, Y, Z)],
            [(x, y, z), (x, Y, z), (x, Y, Z), (x, y, Z)], [(X, y, z), (X, Y, z), (X, Y, Z), (X, y, Z)]]


def _draw(ax, boxes, outlines, lim, title, wmax, red=None, title_color="#1C2433"):
    ax.cla()
    for o in outlines:  # containers: transparent with dark edges
        ax.add_collection3d(Poly3DCollection(_faces(*o), facecolors=(0, 0, 0, 0),
                                             edgecolors="#555555", linewidths=0.6))
    for b in boxes:
        ax.add_collection3d(Poly3DCollection(_faces(*b[:6]), facecolors=CMAP(0.25 + 0.65 * b[6] / wmax),
                                             edgecolors="#333333", linewidths=0.3))
    if red:
        ax.add_collection3d(Poly3DCollection(_faces(*red[:6]), facecolors="#e5383b",
                                             edgecolors="#7a0c0e", linewidths=0.6))
    ax.set_xlim(0, lim[0]); ax.set_ylim(0, lim[1]); ax.set_zlim(0, lim[2])
    ax.set_box_aspect(lim)
    ax.view_init(elev=22, azim=-58)
    ax.set_axis_off()
    ax.set_title(title, fontsize=11, color=title_color)


def _save(fig, update, frames, path, fps):
    OUT.mkdir(parents=True, exist_ok=True)
    FuncAnimation(fig, update, frames=frames).save(path, writer=PillowWriter(fps=fps))
    plt.close(fig)
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB)")


def naive_vs_ep() -> None:
    items = make_instance(cfg.C3_ANIM_N, cfg.C3_ANIM_DIST, cfg.BASE_SEED)  # same as the website
    box = cfg.C3_CONTAINER
    runs = [("3D Naive (layers)", naive.pack(items, box)), ("Extreme Point", extreme_point.pack(items, box))]
    finals = [landing_boxes(items, box, r) for _, r in runs]
    gap = 0.25 * box[0]
    lims = [((r.num_bins) * box[0] + (r.num_bins - 1) * gap, box[1], box[2]) for _, r in runs]
    wmax = max(it[3] for it in items)
    fig = plt.figure(figsize=(11, 4.2), dpi=80)
    axes = [fig.add_subplot(1, 2, k + 1, projection="3d") for k in range(2)]
    fig.subplots_adjust(left=0, right=1, bottom=0, top=0.86, wspace=0.02)
    n = len(items)
    hold = 12

    def update(t):
        k = min(t + 1, n)
        for ax, (name, r), fin, lim in zip(axes, runs, finals, lims):
            done = k == n
            _draw(ax, fin[:k], [(b * (box[0] + gap), 0, 0, *box) for b in range(r.num_bins)], lim,
                  f"{name}: {r.num_bins} container{'s' if r.num_bins > 1 else ''}" if done else f"{name}: item {k} of {n}", wmax)
        fig.suptitle("Same 60 items, two recipes (colour = weight)", fontsize=12)

    _save(fig, update, n + hold, OUT / "naive_vs_ep.gif", fps=8)


def box_search() -> None:
    # first order where a sort rule failed in the box another rule then filled, and the naive
    # rule needed a bigger box (same selection as the website's box-search animation)
    for oid in range(cfg.NUM_ORDERS):
        items = order_items(oid)
        rec = box_recommend.recommend(items, cfg.BOX_CATALOG, trace=True)
        nv = box_recommend.naive_box(items, cfg.BOX_CATALOG, trace=True)
        fails = [t for t in rec.trace if t["outcome"] == "fail" and t["box"] == rec.extra["box"]]
        if len(fails) >= 2 and nv.extra["box_volume"] > rec.extra["box_volume"]:
            break
    panels = [("Naive box choice", panel_states(items, nv, 1)),
              ("Box recommendation", panel_states(items, rec, 1))]
    total = max(len(s) for _, s in panels)
    for _, s in panels:
        s += [s[-1]] * (total - len(s))
    lims = []
    for _, s in panels:
        lx = max(o[0] + o[3] for st in s for o in st["outlines"])
        ly = max(o[1] + o[4] for st in s for o in st["outlines"])
        lz = max([o[5] for st in s for o in st["outlines"]]
                 + [st["failed"][2] + st["failed"][5] for st in s if st["failed"]])
        lims.append((lx, ly, lz))
    wmax = max(it[3] for it in items)
    fig = plt.figure(figsize=(11, 4.4), dpi=80)
    axes = [fig.add_subplot(1, 2, k + 1, projection="3d") for k in range(2)]
    fig.subplots_adjust(left=0, right=1, bottom=0, top=0.8, wspace=0.02)

    def update(t):
        for ax, (name, s), lim in zip(axes, panels, lims):
            st = s[t]
            col = "#c1121f" if st["status"].startswith("✗") else "#2b9348" if st["status"].startswith("✓") else "#1C2433"
            _draw(ax, st["placed"], st["outlines"], lim, f"{name}\n{st['status']}", wmax,
                  red=st["failed"], title_color=col)
        fig.suptitle(f"Choosing a box for order {oid} (red = item that does not fit)", fontsize=12, y=0.99)

    _save(fig, update, total, OUT / "box_search.gif", fps=4)


if __name__ == "__main__":
    naive_vs_ep()
    box_search()
