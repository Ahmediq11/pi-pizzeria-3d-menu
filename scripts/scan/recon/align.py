"""metric depth per view = mono disparity, bent onto the MVS points"""
import sys,os;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
def gb(a,s):
    # fast big gaussian through downsampling
    f=max(1,int(s/6)); h,w=a.shape
    b=cv2.resize(a,(max(1,w//f),max(1,h//f)),interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(b,(0,0),s/f),(w,h),interpolation=cv2.INTER_LINEAR)
def own(v,im):
    with open(f"{SP}/ws/stereo/depth_maps/{v:02}.jpg.geometric.bin","rb") as f:
        h=b""
        while h.count(b"&")<3:h+=f.read(1)
        w,hh=map(int,h.decode().split("&")[:2]);d=np.frombuffer(f.read(),"f4").reshape(hh,w)
    md=cv2.medianBlur(d.copy(),5); y,x=np.where((d>3)&(d<9)&(abs(d-md)<.05)); Z=d[y,x]; K=im["K"]; s=3200/w
    X=np.c_[((x+.5)*s-.5-K[0,2])/K[0,0]*Z,((y+.5)*s-.5-K[1,2])/K[1,1]*Z,Z]; X=(X-im["tl"])@im["Rl"]; r=np.hypot(X[:,0],X[:,1])
    return X[(r<2.8)&(X[:,2]>-.6)&(X[:,2]<1.3)]
def run(v,L,im):
    O=own(v,im); nO=len(O); L=np.vstack([O,L])
    z=np.load(f"{SP}/mono2/{v:02}.npz"); m=z["d"].astype("f4"); x0,y0,x1,y1=z["box"]; h,w=m.shape; s=w/(x1-x0)
    A=np.array([[s,0,-x0*s],[0,h/(y1-y0),-y0*h/(y1-y0)],[0,0,1]])@im["K"]
    X=L@im["Rl"].T+im["tl"]; uv=X@A.T; u=(uv[:,0]/uv[:,2]).astype(int); q=(uv[:,1]/uv[:,2]).astype(int); d=X[:,2]
    ok=(d>1)&(u>=0)&(u<w)&(q>=0)&(q<h); u,q,d=u[ok],q[ok],d[ok]
    isO=np.where(ok)[0]<nO; y=1/d; mm=m[q,u]
    W_=isO*1.; 
    for _ in range(30):
        c=np.polyfit(mm,y,1,w=np.sqrt(W_)); r=y-np.polyval(c,mm); sg=1.48*np.median(abs(r[isO])); W_=isO/(1+(r/(sg+1e-9))**2)**2
    D=(np.polyval(c,m)).astype("f4"); s0=sg
    for sig,k in ((150,3),(70,3),(35,2.5),(16,2.5),(8,2)):
        r=y-D[q,u]; keep=(abs(r)<k*max(sg,2e-4))&(isO|((sig<60)&(abs(r)<.06/d**2)))      # occluded / wrong points drop out
        n=np.zeros((h,w),"f4");t=np.zeros((h,w),"f4")
        np.add.at(n,(q[keep],u[keep]),1);np.add.at(t,(q[keep],u[keep]),r[keep].astype("f4"))
        t/=np.maximum(n,1); n=np.minimum(n,1)
        g=gb(n,sig); D+=gb(t,sig)/(g+{150:1e-6,70:2e-4,35:1e-3,16:4e-3,8:1e-2}[sig])
        r=y-D[q,u]; sg=1.48*np.median(abs(r[isO&(abs(r)<4*sg)]))
    k=cv2.imread(W+f"/masks/{v:02}.jpg.png",0)[y0:y1,x0:x1]; k=cv2.resize(k,(w,h))
    c=max(cv2.findContours((k>127).astype("u1"),0,2)[0],key=cv2.contourArea); k=cv2.drawContours(np.zeros((h,w),"u1"),[c],-1,1,-1)
    print(im["name"],"own pts",isO.sum(),"rms-ish mm global %.2f local %.2f"%(s0*np.median(d)**2*71.7,sg*np.median(d)**2*71.7),flush=True)
    np.savez(f"{SP}/mono2/m{v:02}.npz",z=1/D,A=A,mask=k,sup=gb(n,8))
if __name__=="__main__":
    L,_,_,ims=frame(); 
    for v in map(int,sys.argv[1:] or range(12)): 
        if os.path.exists(f"{SP}/mono2/{v:02}.npz"): run(v,L,ims[v])
