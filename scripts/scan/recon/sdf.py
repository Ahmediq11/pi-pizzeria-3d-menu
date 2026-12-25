import sys,os;SP=os.path.dirname(os.path.abspath(__file__))
import numpy as np,cv2
from scipy.ndimage import gaussian_filter
from tsdf import VX,X0,N
ZT=float(sys.argv[1])
q=np.load(SP+"/tsdf.npz");T=q["T"];O=q["OUT"]; T[(q["W"]<.02)]=np.nan
cur=np.ones(N[:2],"f4"); S=np.empty_like(T)
for k in range(N[2]-1,-1,-1):
    t=T[:,:,k]; ok=~np.isnan(t); cur=np.where(ok,np.sign(t)*np.maximum(abs(t),.05),np.where(cur>0,1,-1)); S[:,:,k]=cur
S[O>=3]=1
z=X0[2]+VX*np.arange(N[2])
# the dough is solid: no see-through gaps inside the outline (slice cuts stay as grooves)
top=np.where((S<0).any(2),1,0).astype("u1"); c=max(cv2.findContours(top,0,2)[0],key=cv2.contourArea); inn=cv2.drawContours(top*0,[c],-1,1,-1)
core=cv2.erode(inn,cv2.getStructuringElement(2,(29,29))); cap=np.clip((z+.13)/.06,-1,1)
S[core>0]=np.minimum(S[core>0],cap[None]); S=np.maximum(S,np.clip((ZT-z)/.06,-1,1)[None,None])   # flat underside on the tray
rim=cv2.GaussianBlur((1-cv2.erode(inn,cv2.getStructuringElement(2,(21,21)))).astype("f4"),(0,0),4)[...,None]
S=gaussian_filter(S,.7)*(1-rim)+gaussian_filter(S,2.4)*rim; S[[0,-1]]=1;S[:,[0,-1]]=1;S[:,:,[0,-1]]=1
np.savez(SP+"/sdf.npz",S=S,x0=X0,vx=VX)
