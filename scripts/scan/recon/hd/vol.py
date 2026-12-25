"""HD fusion: 0.57 mm voxels, slab by slab (low memory), sharper view weighting -> sdf.npz"""
import sys,os,time;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
from scipy.ndimage import gaussian_filter
VX=0.008; X0=np.array([-2.6,-2.6,-0.26]); N=(650,650,168); TR=0.05; ZT=-0.2; t0=time.time()
q=np.load(SP_+"/cam.npz"); V=[]
for v in range(12):
    d=np.load(f"{SP_}/mono2/m{v:02}.npz"); z,A,m,sup=d["z"],d["A"],d["mask"],d["sup"]; h,w=z.shape
    c=max(cv2.findContours(m.astype("u1"),0,2)[0],key=cv2.contourArea); hu=cv2.drawContours(np.zeros((h,w),"u1"),[cv2.convexHull(c)],-1,1,-1); hu[int(np.where(m>0)[0].mean()):]=0; m=np.maximum(m,hu)
    gy,gx=np.gradient(z); cosw=1/np.sqrt(1+(np.hypot(gx,gy)*A[0,0]/z)**2)
    wt=((np.clip((cosw-.12)/.6,0,1)**1.5*(.15+np.minimum(sup*6,1)))**2.2).astype("f4")   # best view dominates: less averaging blur
    V.append(((A@np.c_[q["R"][v],q["t"][v]]).astype("f4"),z.astype("f4"),wt,m.astype("f4")))
S=np.empty(N,"f4"); g=[(X0[k]+VX*np.arange(N[k])).astype("f4") for k in range(3)]; B=50
for i in range(0,N[0],B):
    GX,GY,GZ=np.meshgrid(g[0][i:i+B],g[1],g[2],indexing="ij"); sh=GX.shape; T=np.zeros(sh,"f4");Wt=np.zeros(sh,"f4");O=np.zeros(sh,"u1")
    for P,z,wt,m in V:
        X,Y,Z=[P[k,0]*GX+P[k,1]*GY+P[k,2]*GZ+P[k,3] for k in range(3)]; X=(X/Z).reshape(-1,N[2]*5);Y=(Y/Z).reshape(X.shape)
        s=lambda a:cv2.remap(a,X,Y,cv2.INTER_LINEAR,borderValue=0).reshape(sh)
        d=s(z)-Z; ww=s(wt); mm=s(m); O+=(mm<.3); ok=(d>-TR)&(mm>.5)&(ww>0); ww=np.where(ok,ww,0); T+=np.clip(d/TR,-1,1)*ww; Wt+=ww
    T=np.where(Wt>.004,T/np.maximum(Wt,1e-9),np.nan); cur=np.ones(sh[:2],"f4"); o=np.empty(sh,"f4")
    for k in range(N[2]-1,-1,-1):
        t=T[:,:,k]; cur=np.where(np.isnan(t),np.where(cur>0,1,-1),np.sign(t)*np.maximum(abs(t),.03)); o[:,:,k]=cur
    o[O>=3]=1; S[i:i+B]=o
print("fused",time.time()-t0,flush=True); z=g[2]; el=lambda k:cv2.getStructuringElement(2,(k,k))
top=(S<0).any(2).astype("u1"); c=max(cv2.findContours(top,0,2)[0],key=cv2.contourArea); inn=cv2.drawContours(top*0,[c],-1,1,-1)
core=cv2.erode(inn,el(45))>0; cap=np.clip((z+.13)/.06,-1,1).astype("f4"); fl=np.clip((ZT-z)/.06,-1,1).astype("f4")
for i in range(N[0]):
    a=S[i]; a[core[i]]=np.minimum(a[core[i]],cap); np.maximum(a,fl,out=a)
rim=cv2.GaussianBlur((1-cv2.erode(inn,el(33))).astype("f4"),(0,0),6)[...,None]
a=gaussian_filter(S,3.6); a*=rim; gaussian_filter(S,.75,output=S); S*=1-rim; S+=a; del a
S[[0,-1]]=1;S[:,[0,-1]]=1;S[:,:,[0,-1]]=1; np.save(SP+"/sdf.npy",S); np.savez(SP+"/sdf_meta.npz",x0=X0,vx=VX); print("ok",time.time()-t0)
