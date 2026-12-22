"""Geometry of the surfaces as draw.py wants it: papyrus mask from the surface volume, cell positions from the public mesh. Never reads an ink map."""
import re,json,sys,os,io,tifffile; from ink import *
WHERE={}
CFG={"PHerc1667":("2.399um","20251217075048",2,4),"PHerc0139":("9.362um","20250728140407",0,1)}     # voxel, volume, level near 9.4 um, mesh stride
def ls(p): return re.findall(r"<CommonPrefixes><Prefix>([^<]+)",requests.get(B,params={"list-type":"2","delimiter":"/","prefix":p},timeout=60).text)
def one(a):
    sc,s=a; um,vol,L,st=CFG[sc]; u=float(um[:-2]); q=re.search(r"-(w\d+|title)",s.split("/")[2]); n=(q.group(1) if q else "x")+"_"+s.split("/")[2][:14]
    sv=[x for x in ls(s+"surface-volumes/") if x.split("/")[-2].startswith(um) and x.rstrip("/").endswith(vol+".zarr")]; ms=[x for x in ls(s+"mesh/") if x.endswith(f"on-{vol}-{um}.tifxyz/")]
    if not sv or not ms: return n,"no volume or mesh"
    WHERE[f"{sc}__{n}"]=dict(volume=sv[0]+str(L),um=round(u*2**L,4))
    if os.path.exists(f"geo/{sc}__{n}.npz"): return n,"have"
    V=Z(sv[0]+str(L+3)); full=Z(sv[0]+str(L)).shape; m=V.read(0,V.shape[1],0,V.shape[2],workers=6).any(0)
    P=np.stack([tifffile.imread(io.BytesIO(get(ms[0]+c+".tif"))).astype(np.float64) for c in "xyz"],-1); bad=~(P>0).all(-1); P[bad]=np.nan; mesh=P.shape
    k=st//2; P=P[k::st,k::st]*u if st>1 else P*u                              # one cell = 20 pixels of the level the ink model reads
    H,W=P.shape[:2]; o=10 if st>1 else 0; r=((np.arange(H)*20+o)//8).clip(0,m.shape[0]-1); c=((np.arange(W)*20+o)//8).clip(0,m.shape[1]-1)
    ok=m[np.ix_(r,c)]&np.isfinite(P).all(-1); os.makedirs("geo",exist_ok=True); np.savez_compressed(f"geo/{sc}__{n}.npz",valid=ok,xyz=P.astype(np.float32),um=u*2**L,step=20)
    d=np.nanmedian(np.linalg.norm(np.diff(P,axis=1),axis=-1))
    return n,dict(vol=list(full),mesh20=[mesh[0]*20//2**L,mesh[1]*20//2**L],papyrus_vol=round(float(m.mean()),3),valid=round(float(ok.mean()),3),mesh_ok=round(float(np.isfinite(P).all(-1).mean()),3),cell_um=round(float(d),1))
if __name__=="__main__":
    J=[(sc,s) for sc in CFG for s in ls(sc+"/segments/")]
    with cf.ThreadPoolExecutor(6) as e:
        for a,r in zip(J,e.map(one,J)): print(a[0],*r,flush=True)
    json.dump(dict(sorted(WHERE.items())),open("volumes.json","w"),indent=0); U=9.362
    for f in sorted(os.listdir("iso"))+["prize"]:
        d="prize" if f=="prize" else "iso/"+f; P=np.stack([tifffile.imread(f"{d}/{c}.tif").astype(np.float64) for c in "xyz"],-1); P[~(P>0).all(-1)]=np.nan
        own=f=="prize" or int(f[1:])<47; np.savez_compressed("geo/"+("reserved__" if own else "PHerc0211__")+f+".npz",valid=np.isfinite(P).all(-1),xyz=(P*U).astype(np.float32),um=U,step=20)
    print("DONE")
