"""Snap one fitted winding of PHerc0211 to the sheet and re-grid it. Reads the public surface prediction only: no CT, no ink map."""
import sys,subprocess,os,json; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","pherc0211")); from render import *
w=sys.argv[1]; src=f"band/bandscreen/data/fit_0211/w{w}" if int(w)<47 else f"gaona/meshes/w{w}"; V=Vol(SURF); py=sys.executable
for d in("snap","iso"): os.makedirs(d,exist_ok=True)
def prof(d,o):
    g,_=tifxyz(d); np.save(o,sample(V,g.astype(np.float32),normals(g).astype(np.float32),list(range(-15,16)),16,True)[0])
prof(src,f"snap/p{w}.npy"); best=None
for s in ("1","-1"):
    subprocess.run([py,"band/bandscreen/snap.py","snap",src,f"snap/p{w}.npy",f"snap/w{w}_{s}","--max-off","15","--thr","127","--normal-sign",s],check=True,capture_output=True)
    prof(f"snap/w{w}_{s}",f"snap/c{w}_{s}.npy"); r=json.loads(subprocess.run([py,"band/bandscreen/snap.py","check",f"snap/c{w}_{s}.npy","--max-off","15","--thr","127"],check=True,capture_output=True,text=True).stdout)
    if best is None or r["median_abs_off"]<best[0]["median_abs_off"]: best=(r,s)
subprocess.run([py,"band/isoregrid/iso_regrid.py",f"snap/w{w}_{best[1]}",f"iso/w{w}","--step","20"],check=True,capture_output=True,text=True)
print("OK",w,best[1],json.dumps(best[0]),flush=True)
