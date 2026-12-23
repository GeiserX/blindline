"""Do all surfaces of a scroll face the same way? Share of each surface whose normal points away from the scroll centre (the middle of all surfaces at that height).
Writes side.json next to this file. make_maps.py reads it, and makes no map of a PHerc0211 winding that faces another way than w034."""
import numpy as np,glob,json,os
R={}
for sc in("PHerc1667","PHerc0139","PHerc0211"):
    F=sorted(glob.glob(f"geo/{sc}__*.npz")+(glob.glob("geo/reserved__w*.npz") if sc=="PHerc0211" else [])); P=[np.load(f)["xyz"].astype(float) for f in F]; Q=np.concatenate([p[::4,::4].reshape(-1,3) for p in P]); Q=Q[np.isfinite(Q).all(1)]; e=np.linspace(Q[:,2].min(),Q[:,2].max(),25); m=(e[1:]+e[:-1])/2
    C=[]
    for a,b in zip(e,e[1:]):
        q=Q[(Q[:,2]>=a)&(Q[:,2]<b)]; C.append((q[:,:2].min(0)+q[:,:2].max(0))/2 if len(q)>50 else [np.nan]*2)
    C=np.array(C); g=np.isfinite(C[:,0]); out=[]
    for f,p in zip(F,P):
        n=np.cross(np.gradient(p,axis=1),np.gradient(p,axis=0)); r=np.stack([p[...,k]-np.interp(p[...,2],m[g],C[g,k]) for k in(0,1)],-1); d=(n[...,:2]*r).sum(-1); out.append((f.split("__")[1][:-4],round(float((d[np.isfinite(d)]>0).mean()),2)))
    print(sc,out); R[sc]=dict(sorted(out))
json.dump(R,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"side.json"),"w"),indent=1)
