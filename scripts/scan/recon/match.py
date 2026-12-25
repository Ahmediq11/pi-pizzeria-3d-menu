import sys,os,time;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
import torch,kornia.feature as KF
torch.set_grad_enabled(False)
_,_,_,ims=frame(); n=1150;E_=2.65;g=np.linspace(-E_,E_,n);X,Y=np.meshgrid(g,-g); G=np.stack([X,Y,np.full_like(X,.12)],-1)
if os.path.exists(SP+"/poses.npz"):
    q=np.load(SP+"/poses.npz")
    for v in range(12): ims[v]["Rl"],ims[v]["tl"]=q["R"][v],q["t"][v]
disk=KF.DISK.from_pretrained("depth").eval(); lg=KF.LightGlue("disk").eval(); F=[]
for v,im in enumerate(ims):
    u=(G@im["Rl"].T+im["tl"])@im["K"].T; mp=np.stack([u[...,0]/u[...,2],u[...,1]/u[...,2]],-1).astype("f4")
    I=cv2.remap(cv2.imread(W+"/dense/images/"+im["name"]),mp[...,0],mp[...,1],cv2.INTER_AREA*0+1)
    k=cv2.imread(W+f"/dense/masks/{v:02}.jpg.png",0); c=max(cv2.findContours((k>127).astype("u1"),0,2)[0],key=cv2.contourArea); k=cv2.drawContours(k*0,[cv2.convexHull(c)],-1,255,-1)
    M=cv2.remap(k,mp[...,0],mp[...,1],1)
    f=disk(torch.tensor(I[...,::-1].copy()).permute(2,0,1)[None].float()/255,4096,window_size=5,score_threshold=0.,pad_if_not_divisible=True)[0]
    p=f.keypoints; ok=torch.tensor(M[p[:,1].long().clamp(0,n-1).numpy(),p[:,0].long().clamp(0,n-1).numpy()]>127); p=p[ok]
    px=cv2.remap(mp,p[:,0].numpy(),p[:,1].numpy(),1).reshape(-1,2); F.append((p,f.descriptors[ok],px)); print(v,len(p),flush=True)
out={}; sz=torch.tensor([[n,n]]).float()
for a in range(12):
    for b in range(a+1,12):
        A=[np.degrees(np.arctan2(*ims[k]["C"][:2])) for k in(a,b)]; da=abs((A[0]-A[1]+180)%360-180)
        if da>105 or (a,b)==(2,3): continue
        r=lg({"image0":{"keypoints":F[a][0][None],"descriptors":F[a][1][None],"image_size":sz},"image1":{"keypoints":F[b][0][None],"descriptors":F[b][1][None],"image_size":sz}})
        m=r["matches"][0].numpy(); s=r["scores"][0].numpy(); d=np.linalg.norm(F[a][0][m[:,0]].numpy()-F[b][0][m[:,1]].numpy(),axis=1); k=(s>.3)&(d<160)
        out[f"{a}_{b}"]=m[k]; print(a,b,"%.0f deg"%da,k.sum(),flush=True)
np.savez(SP+"/matches.npz",**out,**{f"p{v}":F[v][2] for v in range(12)})
