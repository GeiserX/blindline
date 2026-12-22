"""Ink maps of the cards: python make_maps.py CARDS.json TEXT_WINDOWS.json VOLUMES.json OUT_DIR [rot|studio] [NAME ...]

Blanks are read from the other face only. Known-text windows are read from both faces. rot: Argus V3 rot, 17 layers. studio: the ink model of the
first PHerc0211 test, 16 layers, PHerc0211 only. Each map holds one card with a margin, so the card starts at row and column MARGIN.
"""
import json, multiprocessing as mp, os, queue, sys, threading, time
import numpy as np
MARGIN, UNREAD = 128, range(47, 95)          # of PHerc0211 w047 to w094 we make no map of the reading face


def jobs(cards, text, kind):
    out = [(c["name"], c["surface"], c["yx"], "other face") for c in cards["cards"]]
    out += [(f"{t['name']}_{f}", f"{t['scroll']}__{t['surface']}", t["yx"], g) for t in text for f, g in (("read", "reading face"), ("other", "other face"))
            if kind == "rot" or f == "read"]
    out = [j for j in out if kind == "rot" or j[1].startswith("PHerc0211__")]
    for n, s, _, face in out:
        w = s.split("__")[1]
        if s.startswith("PHerc0211__w") and int(w[1:]) in UNREAD and face != "other face":
            raise SystemExit(f"{n}: no reading-face map of this winding")
    return out


def layers_of(job, volumes, n):
    """(n layers, H, W) in the order the model reads them. The reading face is forward: along the normal."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pherc0211"))
    import render as R
    from direction import vol17
    from ink import Z
    name, s, (y, x), face = job
    w = s.split("__")[1]
    um = 9.362 if s.startswith("PHerc0211") else volumes[s]["um"]
    h, wd = round(14930 / um) + 2 * MARGIN, round(48520 / um) + 2 * MARGIN
    if s.startswith("PHerc0211"):
        g = R.tifxyz("prize" if w == "prize" else "iso/" + w)[0]
        P, N = (R.up(q, .05, y - MARGIN, x - MARGIN, h, wd) for q in (g, R.normals(g)))
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        o = list(range(-8, 9)) if n == 17 else list(range(-8, 8))
        return R.sample(R.Vol(R.CT), P, N, o if face == "reading face" else o[::-1], 24)[0], um
    v = volumes[s]["volume"]
    return vol17(Z(v), 2 if s.startswith("PHerc1667") else 0, y - MARGIN, y - MARGIN + h, x - MARGIN, x - MARGIN + wd,
                 "forward" if face == "reading face" else "reverse"), um


def read(job, volumes, n):
    t = time.time()
    try:
        return (job, *layers_of(job, volumes, n), time.time() - t)
    except Exception as e:
        return job, None, repr(e), 0


def main(a):
    cards, text, volumes = (json.load(open(f)) for f in a[:3])
    out, kind = a[3], a[4] if len(a) > 4 else "rot"
    os.makedirs(out, exist_ok=True)
    J = [j for j in jobs(cards, text, kind) if not os.path.exists(f"{out}/{j[0]}.npz") and (len(a) < 6 or j[0] in a[5:])]
    q, room = queue.Queue(), threading.Semaphore(6)      # at most 6 volumes wait in memory

    def fetch():
        # reading runs in its own processes, so that it does not slow the model down
        with mp.get_context("spawn").Pool(4) as pool:
            for j in J:
                room.acquire()
                pool.apply_async(read, (j, volumes, 17 if kind == "rot" else 16), callback=q.put)
            pool.close()
            pool.join()
    threading.Thread(target=fetch, daemon=True).start()
    if kind == "rot":
        import ink
        c = ink.load("argus-v3-rot.pth")
        run = lambda v, n: ink.ink(c, np.ascontiguousarray(v))
    else:
        import torch
        sys.path.insert(0, "studio/hf")
        import inference as I
        m = I.load_model("studio/studio-softloss-20261023-ema.safetensors", "mps")

        def run(v, n):
            p = f"{out}/{n}.tmp.npy"
            with torch.autocast("mps", dtype=torch.bfloat16):
                r = np.array(I.predict(m, np.ascontiguousarray(v), p, "mps", 32, "fp32", 64, "hann"))
            os.remove(p)
            return r
    bad = 0
    for _ in J:
        j, v, um, tr = q.get()
        room.release()
        if v is None:
            print("FAIL", j[0], um, flush=True)
            bad += 1
            continue
        t, ok = time.time(), v.any(0)
        o = np.where(ok, run(v, j[0]), 0).astype(np.float32)
        np.savez_compressed(f"{out}/{j[0]}.part.npz", map=np.clip(o, 0, 1), valid=ok)
        os.rename(f"{out}/{j[0]}.part.npz", f"{out}/{j[0]}.npz")
        print(j[0], j[1], j[3], v.shape, "papyrus %.2f" % ok[MARGIN:-MARGIN, MARGIN:-MARGIN].mean(), "read %.0fs model %.0fs" % (tr, time.time() - t), flush=True)
    print("DONE" if not bad else f"{bad} FAILED", flush=True)
    return bad


if __name__ == "__main__":
    sys.exit(bool(main(sys.argv[1:])))
