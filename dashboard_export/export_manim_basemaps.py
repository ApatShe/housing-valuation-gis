"""Generate aligned basemaps + Manim FRAME coordinates for the Asker map scenes.

So the scene never has to reproject: it just places the PNG at the given width/height
(centred at ORIGIN) at low opacity, and drops dots/buildings at the given (x,y) frame
coords. Two layouts:
  wide  - all cleaned sales over an Asker-wide basemap (roads + place names)
  zoom  - the comparables neighbourhood over a street-level basemap (street names)

Writes to ~/personal/manim/scenes/data/: asker_basemap_wide.png, asker_basemap_zoom.png,
avm_layout.json.
"""
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import contextily as cx
from pyproj import Transformer

D = Path("/home/apatshe/personal/manim/scenes/data")
T = Transformer.from_crs(4326, 3857, always_xy=True)
SRC = cx.providers.CartoDB.Voyager  # roads + place/street labels
MAXW, MAXH = 10.0, 5.6              # frame box the map fits into (centred at ORIGIN)


def to3857(lon, lat):
    x, y = T.transform(lon, lat)
    return x, y


def fetch(w, s, e, n, zoom):
    img, ext = cx.bounds2img(w, s, e, n, zoom=zoom, source=SRC, ll=False)  # ext = (W,E,S,N)
    return img, ext


def layout(ext):
    W, E, S, N = ext
    cx_, cy_ = (W + E) / 2, (S + N) / 2
    bw, bh = E - W, N - S
    sc = min(MAXW / bw, MAXH / bh)
    proj = lambda x, y: [round((x - cx_) * sc, 4), round((y - cy_) * sc, 4)]
    return proj, round(bw * sc, 4), round(bh * sc, 4)


pts = json.loads((D / "avm_points.json").read_text())["points"]
cl = json.loads((D / "avm_cluster.json").read_text())
xs, ys = zip(*[to3857(p[0], p[1]) for p in pts])

# ---- WIDE ----
mx = 0.04 * (max(xs) - min(xs))
my = 0.04 * (max(ys) - min(ys))
img_w, ext_w = fetch(min(xs) - mx, min(ys) - my, max(xs) + mx, max(ys) + my, zoom=12)
plt.imsave(D / "asker_basemap_wide.png", img_w)
proj_w, ww, hw = layout(ext_w)
wide = {
    "image": "asker_basemap_wide.png", "width": ww, "height": hw,
    "points": [proj_w(*to3857(p[0], p[1])) + [p[2]] for p in pts],
}

# ---- ZOOM (comparables neighbourhood) ----
# Tight 16:9 box around the cluster (target + every comp + the outlier) so the
# dots fill the frame with only modest padding. The box is the cluster bbox
# padded by `margin`, then expanded on the binding axis to a 16:9 aspect so the
# basemap matches the manim frame and is not stretched. Wrapped in a function so
# we can also produce a WIDER variant (larger margin) for Part 5's map beat,
# where the surrounding streets/footprints must be visible for context. Part 4
# keeps the tight zoom.
ZOOM_AR = MAXW / MAXH        # target aspect (16:9-ish, == wide view)


def build_zoom(cl, margin, out_png, zoom_level=17):
    """Fetch a cropped 16:9 street basemap around the cluster and return
    (block_dict, png_name). `margin` is the fractional padding around the
    outermost dot; a larger margin zooms OUT (more surrounding context)."""
    grp = [cl["target"]] + cl["comps"] + [cl["outlier"]]
    gx, gy = zip(*[to3857(p[0], p[1]) for p in grp])
    ccx, ccy = (min(gx) + max(gx)) / 2, (min(gy) + max(gy)) / 2
    half_x = max((max(gx) - min(gx)) / 2, 1.0) * (1 + margin)
    half_y = max((max(gy) - min(gy)) / 2, 1.0) * (1 + margin)
    # expand the binding axis so half_x / half_y == ZOOM_AR (no stretch)
    if half_x / half_y < ZOOM_AR:
        half_x = half_y * ZOOM_AR
    else:
        half_y = half_x / ZOOM_AR
    req_w, req_e = ccx - half_x, ccx + half_x
    req_s, req_n = ccy - half_y, ccy + half_y
    # bounds2img snaps out to whole tiles → larger (non-16:9) extent; crop the
    # fetched image + extent back to exactly the requested 16:9 box so the dots
    # fill the frame and the basemap keeps the frame's aspect ratio.
    img_z, ext_z = fetch(req_w, req_s, req_e, req_n, zoom=zoom_level)
    fW, fE, fS, fN = ext_z
    rows, cols = img_z.shape[:2]
    c0 = max(0, int(round((req_w - fW) / (fE - fW) * cols)))
    c1 = min(cols, int(round((req_e - fW) / (fE - fW) * cols)))
    r0 = max(0, int(round((fN - req_n) / (fN - fS) * rows)))   # top edge = N
    r1 = min(rows, int(round((fN - req_s) / (fN - fS) * rows)))  # bottom edge = S
    img_z = img_z[r0:r1, c0:c1]
    ext_z = (req_w, req_e, req_s, req_n)
    plt.imsave(D / out_png, img_z)
    proj_z, wz, hz = layout(ext_z)
    block = {
        "image": out_png, "width": wz, "height": hz,
        "target": proj_z(*to3857(*cl["target"][:2])) + [cl["target"][2]],
        "comps": [proj_z(*to3857(c[0], c[1])) + [c[2]] for c in cl["comps"]],
        "outlier": proj_z(*to3857(*cl["outlier"][:2])) + [cl["outlier"][2]],
        "neighbourhood_median": cl["neighbourhood_median"],
        "outlier_pct_above": cl["outlier_pct_above"],
    }
    return block, (wz, hz)


# tight zoom (Part 4 comparables, unchanged framing): ~15 % padding.
zoom, (wz, hz) = build_zoom(cl, 0.15, "asker_basemap_zoom.png", zoom_level=17)
# wider zoom (Part 5 map beat): much more padding so the surrounding streets and
# building footprints around the cluster + outlier stay visible for context.
zoom_wide, (wzw, hzw) = build_zoom(cl, 1.10, "asker_basemap_zoom_wide.png",
                                   zoom_level=18)

(D / "avm_layout.json").write_text(json.dumps(
    {"wide": wide, "zoom": zoom, "zoom_wide": zoom_wide}, ensure_ascii=False))

print("wide:", ww, "x", hw, "| points", len(wide["points"]),
      "| x-range", round(min(p[0] for p in wide["points"]), 2), round(max(p[0] for p in wide["points"]), 2))
print("zoom:", wz, "x", hz, "| target", zoom["target"], "| outlier", zoom["outlier"])
print("zoom_wide:", wzw, "x", hzw, "| target", zoom_wide["target"],
      "| outlier", zoom_wide["outlier"],
      "| comps x-range",
      round(min(c[0] for c in zoom_wide["comps"]), 2),
      round(max(c[0] for c in zoom_wide["comps"]), 2))
print("PNGs:", [p.name for p in D.glob("asker_basemap_*.png")])
