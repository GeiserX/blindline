"""An oblique cut through a scroll: a fitted winding, pushed in and out along its normal in a zigzag.
The cut crosses sheet after sheet at an angle, so no sheet stays on it for longer than a fraction of a letter."""
import numpy as np
from render import *
WH,WW=1595,5183
def extend(g,rows):
    """odd reflection above and below: g(-k)=2g(0)-g(k)"""
    return np.concatenate([2*g[:1]-g[rows:0:-1],g,2*g[-1:]-g[-2:-rows-2:-1]],0)
def tri(t): return 2*np.abs((t%1)-.5)*2-1          # +1..-1..+1, period 1
def oblique(g,x0,slope,axis,phase,amp=60.):
    """g: isometric grid, step 20 voxels; x0: first grid column -> cut grid for one card window"""
    nh,nw=WH//20+3,WW//20+3; g=g[:,x0:x0+nw]
    r=np.isfinite(g).all(-1).all(1); a,b=np.flatnonzero(r)[[0,-1]]; g=g[a:b+1]; assert r[a:b+1].all(),"holes"
    need=max(0,nh-g.shape[0]); 
    if need: g=extend(g,(need+1)//2)
    o=(g.shape[0]-nh)//2; g=g[o:o+nh]
    s=ndimage.gaussian_filter(normals(g),(3,3,0)); s/=np.linalg.norm(s,axis=-1,keepdims=True)
    k=np.arange(nh)[:,None] if axis=="y" else np.arange(nw)[None,:]
    d=amp*tri(k*20*slope/(4*amp)+phase); return g+np.broadcast_to(d,(nh,nw))[...,None]*s
def points(g,h=WH,w=WW,y=0,x=0):
    P=up(g,.05,y,x,h,w); N=up(normals(g),.05,y,x,h,w); return P,N/np.linalg.norm(N,axis=-1,keepdims=True)
def widest(P,N,surf):
    """mm: diameter of the largest circle inside one sheet crossing (public surface prediction)"""
    m=sample(surf,P,N,[0],nearest=True)[0][0]>127
    d=ndimage.distance_transform_edt(np.pad(m,1))*2*.009362
    return float(d.max()),float(m.mean()),m
