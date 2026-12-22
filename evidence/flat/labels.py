"""Text windows by rule: on each surface the lattice window (1/8 card) with the highest share of public ink labels and at least 70% papyrus."""
import re,json,sys; from ink import *
import numcodecs,struct
def lab2(p,lv):
    m=json.loads(get(f"{p}/{lv}/zarr.json")); H,W=m["shape"]; ch=m["chunk_grid"]["configuration"]["chunk_shape"]; c=m["codecs"][0]["configuration"]["chunk_shape"][0]; b=get(f"{p}/{lv}/c/0/0")
    if b is None: raise SystemExit("no label shard "+p)
    ny,nx=ch[0]//c,ch[1]//c; ix=np.frombuffer(b[-(ny*nx*16+4):-4],"<u8").reshape(ny,nx,2); o=np.zeros(ch,np.uint8); k=numcodecs.Blosc()
    for j in range(ny):
        for i in range(nx):
            a,n=int(ix[j,i,0]),int(ix[j,i,1])
            if a!=2**64-1: o[j*c:(j+1)*c,i*c:(i+1)*c]=np.frombuffer(k.decode(b[a:a+n]),np.uint8).reshape(c,c)
    return o[:H,:W]
def ls(p):
    t=requests.get(B,params={"list-type":"2","delimiter":"/","prefix":p},timeout=60).text; return re.findall(r"<CommonPrefixes><Prefix>([^<]+)",t)
def main():
    CFG={"PHerc1667":("2.399um","20251217075048",2,9.596),"PHerc0139":("9.362um","20250728140407",0,9.362)}
    out=[]
    for sc,(um,vol,L,px) in CFG.items():
        h,w=round(14930/px/8),round(48520/px/8)
        for s in ls(sc+"/segments/"):
            lp=[x for x in ls(s+"ink-labels/") if vol in x]
            if not lp: continue
            lp=ls(lp[0])[0]; sv=[x for x in ls(s+"surface-volumes/") if x.split("/")[-2].startswith(um) and vol in x and "-t2" not in x]
            V=Z(sv[0]+str(L+3)); Hh,Ww=V.shape[1:]; y=lab2(lp+"inklabels.zarr",L+3)>0; u=lab2(lp+"supervision.zarr",L+3)>0
            mid=V.read(0,Hh,0,Ww).any(0); print(s.split("/")[2][:34],"vol",V.shape,"lab",y.shape,"ink %.3f sup %.3f papyrus %.3f"%(y.mean(),u.mean(),mid.mean()),flush=True)
            def I2(a): c=np.zeros((a.shape[0]+1,a.shape[1]+1)); c[1:,1:]=a.astype(np.float64).cumsum(0).cumsum(1); return c
            hh,ww=min(y.shape[0],Hh),min(y.shape[1],Ww); y,mid2=y[:hh,:ww],mid[:hh,:ww]; A,M=I2(y),I2(mid2); b=None
            for r in sorted(set(range(0,max(1,hh-h+1),h//8))|{max(0,hh-h)}):
                for c in sorted(set(range(0,max(1,ww-w+1),w//8))|{max(0,ww-w)}):
                    q=lambda T:(T[min(hh,r+h),min(ww,c+w)]-T[r,min(ww,c+w)]-T[min(hh,r+h),c]+T[r,c])/(h*w)
                    if q(M)>=.7 and (b is None or q(A)>b[0]): b=(q(A),r,c,q(M))
            if b: out.append(dict(scroll=sc,seg=s,sv=sv[0],lab=lp,level=L,um=px,yx=[b[1]*8,b[2]*8],label_share=round(b[0],4),papyrus=round(b[3],3))); print("   best",out[-1]["yx"],out[-1]["label_share"],out[-1]["papyrus"],flush=True)
    json.dump(out,open("text.json","w"),indent=0); print("DONE")
if __name__=="__main__": main()
