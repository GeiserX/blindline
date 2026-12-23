"""Sample a public zarr volume along the normals of a tifxyz surface (or of a cut made from one). numpy + requests only."""
import json, os, sys, time, concurrent.futures as cf
import numpy as np, requests, tifffile, threading
from scipy import ndimage
S3="https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0211/"
CT=S3+"volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr/0"
SURF=S3+"representations/predictions/surfaces/20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr/0"
_t=threading.local()
class Vol:
    def __init__(s,url):
        s.url=url; s.meta=requests.get(url+"/.zarray",timeout=60).json(); s.c=s.meta["chunks"]; s.sep=s.meta.get("dimension_separator","."); s.shape=s.meta["shape"]
        s.codec=None; s.tag='ct' if 'volumes' in url else 'surf'; os.makedirs('cache/'+s.tag,exist_ok=True)
        if s.meta["compressor"]:
            import numcodecs; s.codec=numcodecs.get_codec(s.meta["compressor"])
    def get(s,k):
        p=f"cache/{s.tag}/{'_'.join(map(str,k))}"
        if os.path.exists(p): return np.fromfile(p,np.uint8).reshape(s.c) if os.path.getsize(p) else None
        a=s.fetch(k); t=f"{p}.{threading.get_ident()}"; open(t,"wb").write(b"" if a is None else a.tobytes()); os.replace(t,p); return a
    def fetch(s,k):
        if not hasattr(_t,"s"): _t.s=requests.Session()
        for a in range(6):
            try:
                r=_t.s.get(f"{s.url}/{s.sep.join(map(str,k))}",timeout=60)
                if r.status_code==404: return None      # an empty chunk is not stored. Any other error stops the run
                r.raise_for_status(); b=r.content
                if s.codec: b=s.codec.decode(b)
                return np.frombuffer(b,np.uint8).reshape(s.c)
            except requests.RequestException:
                time.sleep(1+a)
        raise RuntimeError(f"chunk {k} failed")
    def load(s,pts,pad=2):
        """dense block bounding index table for the chunks near pts (N,3 zyx)"""
        k=set()
        q=np.concatenate([np.unique(((pts[i:i+1000000]+d)//np.array(s.c)).astype(np.int32),axis=0) for i in range(0,len(pts),1000000) for d in np.array(list(np.ndindex(2,2,2)),np.float32)*2*pad-pad]); q=np.unique(q,axis=0)
        return [tuple(int(v) for v in r) for r in q if (r>=0).all() and all(r[i]*s.c[i]<s.shape[i] for i in range(3))]
def sample(vol,P,N,offs,workers=48,nearest=False):
    """P,N (H,W,3) zyx; -> uint8 (len(offs),H,W), trilinear"""
    H,W=P.shape[:2]; ok=np.isfinite(P).all(-1)&np.isfinite(N).all(-1); p=P[ok].astype(np.float32); n=N[ok].astype(np.float32)
    ends=np.concatenate([p+n*o for o in (offs[0],offs[len(offs)//2],offs[-1])]); keys=vol.load(ends,6)
    idx={}; data=[np.zeros(vol.c,np.uint8)]
    with cf.ThreadPoolExecutor(workers) as ex:
        for k,a in zip(keys,ex.map(vol.get,keys)):
            if a is not None: idx[k]=len(data); data.append(a)
    data=np.stack(data); lo=np.min(keys,0); hi=np.max(keys,0)+2
    tab=np.zeros(hi-lo+1,np.int32); 
    for k,i in idx.items(): tab[tuple(np.array(k)-lo)]=i
    c=np.array(vol.c)
    def at(q):
        ck=q//c-lo; good=((ck>=0)&(ck<np.array(tab.shape))).all(-1); r=np.zeros(len(q),np.float32); g=q[good]; m=ck[good]; l=g%c
        r[good]=data[tab[m[:,0],m[:,1],m[:,2]],l[:,0],l[:,1],l[:,2]]; return r
    def plane(o):
        q=p+n*o
        if nearest: v=at(np.rint(q).astype(np.int64))
        else:
            f=np.floor(q); w=q-f; f=f.astype(np.int64); v=0
            for d in np.ndindex(2,2,2): v=v+at(f+d)*np.prod(np.where(d,w,1-w),axis=1)
        out=np.zeros((H,W),np.uint8); out[ok]=np.clip(np.rint(v),0,255); return out
    with cf.ThreadPoolExecutor(8) as ex: return np.stack(list(ex.map(plane,offs))),len(keys),len(idx)
def tifxyz(d):
    g=np.stack([tifffile.imread(f"{d}/{c}.tif").astype(np.float64) for c in "zyx"],-1); g[(g[...,2]<=0)|(g[...,0]<=0)]=np.nan
    return g,json.load(open(f"{d}/meta.json"))["scale"][0]
def up(g,s,y0,x0,h,w):
    """grid -> pixel points (bilinear) for the canvas window"""
    Y=(np.arange(y0,y0+h))*s; X=(np.arange(x0,x0+w))*s
    yy,xx=np.meshgrid(Y,X,indexing="ij"); return np.stack([ndimage.map_coordinates(g[...,k],[yy,xx],order=1,mode="constant",cval=np.nan) for k in range(3)],-1).astype(np.float32)
def normals(g,sig=0):
    n=np.cross(np.gradient(g,axis=1),np.gradient(g,axis=0)); return n/np.linalg.norm(n,axis=-1,keepdims=True)
