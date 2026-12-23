"""Argus V3 (rot) on a surface volume, with the model, layer and blend code of villa adbc99a. Only file reading and the input
normalisation are ours: the official ones need a C++ package."""
import sys, types, os, math, time, json, threading, concurrent.futures as cf
import numpy as np, requests, torch
class _N:                                      # vc_reader.transforms.Normalize, mode "robust", for uint8 values
    def __init__(s, mode, lower=1., upper=99., **k): assert mode == "robust"; s.lo, s.hi = lower, upper
    def __call__(s, x):
        a = np.asarray(x).reshape(-1); lo, hi = np.percentile(a.astype(np.float64), (s.lo, s.hi))
        c = np.clip(a, np.float32(lo), np.float32(hi)).astype(np.float64); m = np.median(c); d = 1.4826*np.median(np.abs(c-m))
        if d < 1e-6:
            d = c.std()
            if d < 1e-6: d = (hi-lo)/2 if (hi-lo)/2 >= 1e-6 else 1.
        return ((c-m)/d).astype(np.float32).reshape(np.shape(x))
def _m(n, **k):
    m = types.ModuleType(n); m.__dict__.update(k); m.__getattr__ = lambda a: (_ for _ in ()).throw(AttributeError(a)) if a.startswith("__") else type(a, (), {}); sys.modules[n] = m; return m
v = _m("vc_reader"); v.__path__ = []; v.transforms = _m("vc_reader.transforms", Normalize=_N); v.images = _m("vc_reader.images"); v.reader = _m("vc_reader.reader")
from vesuvius.ink_detection.inference import infer as I
from pathlib import Path
B = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/"
_t = threading.local()
def get(k):
    if not hasattr(_t, "s"): _t.s = requests.Session()
    for a in range(7):
        try:
            r = _t.s.get(B+k, timeout=60)
            if r.status_code == 404: return None      # an empty chunk is not stored. Any other error stops the run
            r.raise_for_status(); return r.content
        except requests.RequestException: time.sleep(1+a)
    raise RuntimeError("fetch "+k)
def listing(p):
    r=requests.get(B,params={"list-type":"2","delimiter":"/","prefix":p},timeout=60); r.raise_for_status(); return r.text
class Z:
    """a public Zarr v2 level, uint8 zyx"""
    def __init__(s, path):
        s.p = path.rstrip("/"); s.m = json.loads(get(s.p+"/.zarray")); s.shape = tuple(s.m["shape"]); s.c = s.m["chunks"]; s.sep = s.m.get("dimension_separator", ".")
        assert s.m["dtype"] in ("|u1", "u1") and s.m["order"] == "C"; import numcodecs; s.k = numcodecs.get_codec(s.m["compressor"]) if s.m["compressor"] else None
    def read(s, y0, y1, x0, x1, z=None, workers=24):
        """rows y0:y1, columns x0:x1 (may pass the edge: zeros), layers z"""
        z = np.arange(s.shape[0]) if z is None else np.asarray(z); out = np.zeros((len(z), y1-y0, x1-x0), np.uint8); cz, cy, cx = s.c
        zs = sorted({int(a)//cz for a in z}); H, W = s.shape[1:]
        J = [(k, j, i) for k in zs for j in range(max(0, y0)//cy, (min(H, y1)-1)//cy+1) for i in range(max(0, x0)//cx, (min(W, x1)-1)//cx+1)]
        def f(t):
            k, j, i = t; b = get(f"{s.p}/{s.sep.join(map(str, t))}")
            if b is None: return
            a = np.frombuffer(s.k.decode(b) if s.k else b, np.uint8).reshape(s.c)
            a0, a1, b0, b1 = max(y0, j*cy), min(y1, (j+1)*cy, H), max(x0, i*cx), min(x1, (i+1)*cx, W)
            n = [q for q, l in enumerate(z) if l//cz == k]
            out[n, a0-y0:a1-y0, b0-x0:b1-x0] = a[[int(z[q]) % cz for q in n], a0-j*cy:a1-j*cy, b0-i*cx:b1-i*cx]
        with cf.ThreadPoolExecutor(workers) as e: list(e.map(f, J))
        return out
def load(ck, dev="mps"):
    c = I.configure_single_model(Path(ck), amp_dtype="none") if False else I.configure_single_model(Path(ck), amp_dtype=AMP); c.model.to(dev); return c
AMP = "auto"
def layers(depth, n, direction): return I.select_layer_indices(depth, layer_start=None, layer_end=None, output_depth=n, direction=direction)
def ink(c, vol, dev="mps", batch=8, stop=lambda: None):
    """vol: (depth, H, W) uint8, layers already in reading order -> probability"""
    P = c.patch_size; D, H, W = vol.shape; assert D == c.input_depth
    st = I.resolve_patch_stride(patch_size=P, overlap=.5, explicit_stride=None); w = I.compute_importance_map_2d(patch_size=(P, P), mode="hann").numpy()
    S = np.zeros((H, W), np.float32); T = np.zeros((H, W), np.float32); todo = []
    for y in I._sliding_positions_1d(H, P, st):
        for x in I._sliding_positions_1d(W, P, st):
            if vol[:, y:y+P, x:x+P].any(): todo.append((y, x))
    def prep(q):
        y, x = q; a = np.zeros((P, P, D), np.float32); b = vol[:, y:y+P, x:x+P].transpose(1, 2, 0); a[:b.shape[0], :b.shape[1]] = b
        return I.normalize_flat_patch(a.transpose(2, 0, 1), c.preprocessing)
    with torch.inference_mode(), cf.ThreadPoolExecutor(6) as e:
        for i in range(0, len(todo), batch):
            q = todo[i:i+batch]; t = torch.from_numpy(np.stack(list(e.map(prep, q)))[:, None]).to(dev)
            p = I.logits_to_probabilities(c.model(t), image_hw=(P, P)).float().cpu().numpy()[:, 0]
            for (y, x), a in zip(q, p):
                h, k = min(P, H-y), min(P, W-x); S[y:y+h, x:x+k] += (a*w)[:h, :k]; T[y:y+h, x:x+k] += w[:h, :k]
    return S/np.maximum(T, 1e-6)
