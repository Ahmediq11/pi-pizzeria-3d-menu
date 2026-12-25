import sys,os,time;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
VX=0.0125; X0=np.array([-2.75,-2.75,-0.7]); N=(440,450,150); TR=0.06
if __name__=="__main__":
    _,_,_,ims=frame()
    g=[X0[k]+VX*np.arange(N[k]) for k in range(3)]
    T=np.zeros(N,"f4");Wt=np.zeros(N,"f4"); F=np.zeros(N,"u1"); OUT=np.zeros(N,"u1")
    GX,GY,GZ=[a.astype("f4") for a in np.meshgrid(*g,indexing="ij")]
    for v in range(12):
        q=np.load(f"{SP}/mono2/m{v:02}.npz"); z,A,m,sup=q["z"],q["A"],q["mask"],q["sup"]; h,w=z.shape
        c=max(cv2.findContours(m.astype("u1"),0,2)[0],key=cv2.contourArea); hu=cv2.drawContours(np.zeros((h,w),"u1"),[cv2.convexHull(c)],-1,1,-1); hu[int(np.where(m>0)[0].mean()):]=0; m=np.maximum(m,hu)
        P=A@np.c_[ims[v]["Rl"],ims[v]["tl"]]
        X=P[0,0]*GX+P[0,1]*GY+P[0,2]*GZ+P[0,3];Y=P[1,0]*GX+P[1,1]*GY+P[1,2]*GZ+P[1,3];Z=P[2,0]*GX+P[2,1]*GY+P[2,2]*GZ+P[2,3]
        X/=Z;Y/=Z; X=X.astype("f4");Y=Y.astype("f4")
        # slope weight: surfaces seen edge-on (incl. smeared depth edges) count little
        gy,gx=np.gradient(z); f=A[0,0]; sl=np.hypot(gx,gy)*f/z; cosw=1/np.sqrt(1+sl**2)
        wt=(np.clip((cosw-.12)/.6,0,1)**1.5*(.15+np.minimum(sup*6,1))).astype("f4")
        S=lambda a:cv2.remap(a.astype("f4"),X.reshape(-1,3000),Y.reshape(-1,3000),cv2.INTER_LINEAR,borderValue=0).reshape(N)
        d=S(z)-Z.astype("f4"); ww=S(wt); mm=S(m); 
        OUT+=((mm<.3)).astype("u1")
        ok=(d>-TR)&(mm>.5)&(ww>0)
        t=np.clip(d/TR,-1,1); T[ok]+=(t*ww)[ok]; Wt[ok]+=ww[ok]; print(v,ims[v]["name"],flush=True)
    T=np.where(Wt>0,T/np.maximum(Wt,1e-6),np.nan).astype("f4")
    np.savez(SP+"/tsdf.npz",T=T,W=Wt,OUT=OUT)
    # preview: first zero crossing from the top
    s=np.where(np.isnan(T),-1,T); s[OUT>=3]=1
    ins=s[:,:,::-1]<0; H=np.where(ins.any(2),g[2][-1]-ins.argmax(2)*VX,-1)
    H=H.T[::-1]; cv2.imwrite(SP+"/tsdf_h.jpg",cv2.resize(cv2.applyColorMap((np.clip((H+.2)/.9,0,1)*255).astype("u1"),cv2.COLORMAP_TURBO),None,fx=2,fy=2))
