import sys,os,json,time,queue,threading,torch; from cut import *
sys.path.insert(0,'studio/studio-multiscroll-cpt-20261023/hf'); import inference as I
from PIL import Image
os.makedirs("maps",exist_ok=True); C=Vol(CT); S=Vol(SURF); F=list(range(-8,8)); R=F[::-1]  # the frozen cards used 8..-7, one voxel off: NOTES.md
jobs=[]
V9="data/v9m/mesh/normalized-tifxyz"
def whole(name,mesh,offs): jobs.append((name,lambda: sample(C,*points(tifxyz(mesh)[0],tifxyz(mesh)[0].shape[0]*20,tifxyz(mesh)[0].shape[1]*20),offs,40)[0],{}))
def arr(name,f,rev): jobs.append((name,lambda: np.ascontiguousarray(np.load(f)[::-1] if rev else np.load(f)),{}))
whole("chk_v9_ours",V9,F)
arr("v9_rev","data/v9_planes16.npy",1); arr("v6_rev","data/v6_planes16.npy",1)
for w in ("034","032","033","035","036"):
    whole(f"w{w}_fwd",f"iso/w{w}",F); whole(f"w{w}_rev",f"iso/w{w}",R)
for w in ("032","034","036"):
    for d in (15,-15): whole(f"w{w}_off{d:+d}",f"iso/w{w}",[o+d for o in F])
KIND=[(.18,"y"),(.36,"x"),(.18,"x"),(.36,"y")]
def cutjob(name,w,part,i):
    def f():
        g=tifxyz(f"iso/f{w:03d}")[0]; ok=np.isfinite(g).all(-1)
        # longest run of columns that share a block of >=30 full rows, window centred in its part
        need=WW//20+3; best=None
        for x in range(0,ok.shape[1]-need+1,4):
            n=ok[:,x:x+need].all(1).sum()
            if n>=30: best=(best or [])+[x]
        if not best: raise ValueError("no hole-free window")
        x=best[len(best)//2] if part==0 else best[0] if part==1 else best[-1]
        if part==2 and best[-1]-best[0]<need: raise ValueError("no second window")
        sl,ax=KIND[i%4]; P,N=points(oblique(g,x,sl,ax,(i*0.382)%1)); wd,on,_=widest(P,N,S)
        info[name]=dict(winding=w,x0=x,slope=sl,axis=ax,phase=round((i*0.382)%1,3),widest_mm=round(wd,3),on_sheet=round(on,3)); return sample(C,P,N,F,40)[0]
    jobs.append((name,f,{}))
info={}; i=0
for w in range(47,95):
    two=w>=71
    for part in ((1,2) if two else (0,)): cutjob(f"cut{i:02d}",w,part,i); i+=1
if len(sys.argv)>1: jobs=[j for j in jobs if j[0].startswith(tuple(sys.argv[1:]))]
jobs=[j for j in jobs if not os.path.exists(f"maps/{j[0]}.png")]
q=queue.Queue(3); todo=queue.Queue(); [todo.put(j) for j in jobs]
def prod():
    while True:
        try: n,f,_=todo.get_nowait()
        except queue.Empty: return
        t=time.time()
        try: q.put((n,f(),time.time()-t))
        except Exception as e: q.put((n,repr(e),0))
for _ in range(3): threading.Thread(target=prod,daemon=True).start()
m=I.load_model('weights.safetensors','mps')
for _ in jobs:
    n,v,tr=q.get()
    if isinstance(v,str): print("FAIL",n,v,flush=True); open(f"maps/{n}.fail","w").write(v); continue
    t=time.time()
    with torch.autocast('mps',dtype=torch.bfloat16): o=np.array(I.predict(m,v,f"/tmp/bl0211_{n}.npy",'mps',32,'fp32',64,'hann'))
    os.remove(f"/tmp/bl0211_{n}.npy")
    if n in info: json.dump(info[n],open(f"maps/{n}.json","w"))
    val=(v!=0).any(0); im=np.clip(np.rint(o*254)+1,1,255).astype(np.uint8); im[~val]=0; Image.fromarray(im).save(f"maps/{n}.tmp.png"); os.rename(f"maps/{n}.tmp.png",f"maps/{n}.png")
    print(n,v.shape,"render %.0fs model %.0fs"%(tr,time.time()-t),"mean %.3f"%o[val].mean(),info.get(n,""),flush=True)
print("DONE",flush=True)
