"""Known-text windows: text.json (label share) -> geo/reserved__text_*.npz and text_windows.json. Reads no ink map."""
import json, sys, numpy as np, shutil, glob, os
geo, tj = sys.argv[1:3]
T = json.load(open(tj)); out = []
def cell_window(z): return [int(round(mm*1000/float(z["um"])/int(z["step"]))) for mm in (14.93, 48.52)]
def put(name, sc, src, cell=None):
    z = dict(np.load(src)); h, w = cell_window(z); H, W = z["valid"].shape
    c = cell or [(H-h)//2, (W-w)//2]; a, b = max(0, c[0]), max(0, c[1]); share = z["valid"][a:c[0]+h, b:c[1]+w].sum()/(h*w)
    if not os.path.basename(src).startswith("reserved__"): np.savez_compressed(f"{geo}/reserved__text_{name}.npz", **z, cells=np.array([c]))
    out.append(dict(name=name, scroll=sc, surface=os.path.basename(src)[:-4].split("__")[1], cell=c, yx=[c[0]*20, c[1]*20], share=round(float(share), 3)))
for sc, n in (("PHerc1667", 3), ("PHerc0139", 2)):
    if sc == "PHerc0139": put("title", sc, glob.glob(f"{geo}/{sc}__title_*.npz")[0])
    for t in sorted([t for t in T if t["scroll"] == sc], key=lambda t: -t["label_share"])[:n]:
        d = t["seg"].split("/")[2]; f = glob.glob(f"{geo}/{sc}__{d[15:19]}_{d[:14]}.npz")[0]; put(sc[5:]+"_"+d[15:19], sc, f, [round(v/20) for v in t["yx"]])
for n in ("prize", "w034", "w032"): put("0211_"+n, "PHerc0211", f"{geo}/reserved__{n}.npz")
json.dump(out, open(sys.argv[3], "w"), indent=0); [print(o) for o in out]
