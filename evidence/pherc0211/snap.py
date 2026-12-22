import sys,subprocess,os; from render import *
w=sys.argv[1]; src=f"band/bandscreen/data/fit_0211/w{w}"; V=Vol(SURF); py=sys.executable
def prof(d,o):
    g,_=tifxyz(d); np.save(o,sample(V,g.astype(np.float32),normals(g).astype(np.float32),list(range(-15,16)),24,True)[0])
prof(src,f"snap/p{w}.npy"); best=None
for s in ("1","-1"):
    subprocess.run([py,"band/bandscreen/snap.py","snap",src,f"snap/p{w}.npy",f"snap/w{w}_{s}","--max-off","15","--thr","127","--normal-sign",s],check=True,capture_output=True)
    prof(f"snap/w{w}_{s}",f"snap/c{w}.npy"); r=json.loads(subprocess.run([py,"band/bandscreen/snap.py","check",f"snap/c{w}.npy","--max-off","15","--thr","127"],check=True,capture_output=True,text=True).stdout)
    print(w,s,r,flush=True)
    if best is None or r["median_abs_off"]<best[0]: best=(r["median_abs_off"],s)
print(w,subprocess.run([py,"band/isoregrid/iso_regrid.py",f"snap/w{w}_{best[1]}",f"iso/w{w}","--step","20"],check=True,capture_output=True,text=True).stdout.strip().splitlines()[-1][:300])
