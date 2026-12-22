"""Direction control on PHerc0211: our own layers of the prize surface (along the mesh normal) against the published map of the bucket volume."""
from ink import *; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","pherc0211")); import render as R, tifffile, io, re
S="PHerc0211/segments/20261028201525-crop1711-lines123-v9/ink-detection/"
k=[x for x in re.findall(r"<Key>([^<]+)",listing(S)) if "argus-v3" in x and x.endswith(".tif")][0]
ref=tifffile.imread(io.BytesIO(get(k))).astype(np.float32); C=R.Vol(R.CT); g=R.tifxyz("prize")[0]; h,w=g.shape[0]*20,g.shape[1]*20
P=R.up(g,.05,0,0,h,w); N=R.up(R.normals(g),.05,0,0,h,w); N/=np.linalg.norm(N,axis=-1,keepdims=True); t0=time.time(); v=R.sample(C,P,N,list(range(-8,9)),32)[0]; print("render %.0fs"%(time.time()-t0),v.shape,ref.shape,flush=True)
c=load("argus-v3-rot.pth"); m=v.any(0)[:ref.shape[0],:ref.shape[1]]
for n,a in (("along the normal",v),("against the normal",v[::-1])):
    t0=time.time(); o=ink(c,a.copy())[:ref.shape[0],:ref.shape[1]]; print(n,"r with the published map %.3f"%np.corrcoef(o[m],ref[:m.shape[0],:m.shape[1]][m])[0,1],"%.0fs"%(time.time()-t0),flush=True)
