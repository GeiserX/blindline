"""Which depth order is the reading face? Argus V3 rot in both orders on the best label window of every labelled surface, against the public ink labels."""
from labels import *; from scipy.stats import rankdata
def vol17(V,L,y0,y1,x0,x1,direction):
    """the layers the model reads, near 9.4 um deep, in the given order"""
    D=V.shape[0]
    if L==2:
        n=84; s=math.ceil((D-n)/2); a=V.read(y0,y1,x0,x1,np.arange(s,s+n)); v=np.rint(a.reshape(n//4,4,*a.shape[1:]).astype(np.float32).mean(1)).astype(np.uint8); i=layers(n//4,17,direction); return v[i]
    return V.read(y0,y1,x0,x1,layers(D,17,direction))
def auc(s,y):
    r=rankdata(s); n=y.sum(); m=len(y)-n; return (r[y].sum()-n*(n+1)/2)/(n*m)
if __name__=="__main__":
    sc=sys.argv[1]; c=load("argus-v3-rot.pth"); assert c.input_depth==17; T=[t for t in json.load(open("text.json")) if t["scroll"]==sc]; A={"forward":[],"reverse":[]}; Y=[]
    for t in T:
        L=t["level"]; V=Z(t["sv"]+str(L)); h,w=round(14930/t["um"]),round(48520/t["um"]); y0,x0=t["yx"]; M=128; t0=time.time(); f=vol17(V,L,y0-M,y0+h+M,x0-M,x0+w+M,"forward")
        rd=time.time()-t0; y=lab2(t["lab"]+"inklabels.zarr",L)>0; u=lab2(t["lab"]+"supervision.zarr",L)>0; g=lambda a:np.pad(a,((0,max(0,y0+h-a.shape[0])),(0,max(0,x0+w-a.shape[1]))))[y0:y0+h,x0:x0+w]; y,u=g(y),g(u); k=u&f.any(0)[M:-M,M:-M]; k[1::2]=False; k[:,1::2]=False; r={}; Y.append(y[k])
        for d in A:
            v=f if d=="forward" else f[::-1]; o=ink(c,v)[M:-M,M:-M]; A[d].append(o[k]); r[d]=round(auc(o[k],y[k]),3) if 0<y[k].sum()<k.sum() else None
        print(sc,t["seg"].split("/")[2][15:20],r,"labelled px",int(k.sum()),"ink %.2f"%y[k].mean(),"read %.0fs all %.0fs"%(rd,time.time()-t0),flush=True)
    Y=np.concatenate(Y); print("ALL",sc,{d:round(auc(np.concatenate(A[d]),Y),4) for d in A})
