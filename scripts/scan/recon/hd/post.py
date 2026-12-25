"""albedo.png -> metres, gloss map and a photo-derived fine normal map (pores, crumbs, grated cheese)"""
import os,sys;SP=os.path.dirname(os.path.abspath(__file__))
import cv2,numpy as np
U=0.33/4.6; ROT=np.radians(90-177); OUT=SP+"/out"; os.makedirs(OUT,exist_ok=True)
M=np.load(SP+"/hd.npz"); c,s=np.cos(ROT),np.sin(ROT); v=(M["v"]@np.array([[c,-s,0],[s,c,0],[0,0,1]]).T*U).astype("f4"); v[:,2]-=v[:,2].min()
o=v[v[:,2]<.012]; h=cv2.convexHull(o[:,:2].astype("f4"))[:,0]; (cx,cy),r=cv2.minEnclosingCircle(h); v[:,0]-=cx; v[:,1]-=cy; print("r cm",r*100,"h cm",v[:,2].max()*100)
np.savez(OUT+"/scan_mesh.npz",v=v,f=M["f"],uv=M["uv"])
a=cv2.imread(SP+"/albedo.png"); n=a.shape[0]; cv2.imwrite(OUT+"/albedo.jpg",a,[1,97])
b=cv2.cvtColor(cv2.GaussianBlur(cv2.resize(a,(2048,2048),interpolation=cv2.INTER_AREA),(0,0),2),cv2.COLOR_BGR2HSV).astype("f4")
hh,sa,va=b[...,0],b[...,1]/255,b[...,2]/255; dough=np.clip((hh-13)/6,0,1)*np.clip((32-hh)/4,0,1)*np.clip((sa-.33)/.15,0,1)*np.clip((va-.5)/.2,0,1)
ro=cv2.GaussianBlur((.56+.3*dough).astype("f4"),(0,0),3); mr=np.zeros((2048,2048,3),"u1"); mr[...,1]=(ro*255).astype("u1"); cv2.imwrite(OUT+"/rough.png",mr)
# height from shading: band-passed luminance, limited so shine and dark olives do not become bumps
L=cv2.cvtColor(a,6).astype("f4"); cov=np.load(SP+"/albedo.png.cov.npy").astype("f4")
bl=lambda x,k:cv2.GaussianBlur(x*cov,(0,0),k)/np.maximum(cv2.GaussianBlur(cov,(0,0),k),1e-3)
hp=bl(L,1.1)-bl(L,7); hp=12*np.tanh(hp/12)
k=cv2.resize(.45+.55*dough.astype("f4"),(n,n))*np.clip((L-55)/70,0,1)*np.where(L>238,.3,1); hp=hp*cv2.GaussianBlur(k.astype("f4"),(0,0),2)
edge=cv2.GaussianBlur(cv2.erode(cov,np.ones((9,9),"u1")),(0,0),2)
gx=cv2.Sobel(hp,cv2.CV_32F,1,0,ksize=3)/8*edge; gy=cv2.Sobel(hp,cv2.CV_32F,0,1,ksize=3)/8*edge; K=.11
N=np.dstack([np.ones_like(gx),gy*K,-gx*K]); N/=np.linalg.norm(N,axis=2,keepdims=True)   # BGR = z,y(up),x
cv2.imwrite(OUT+"/normal.png",np.clip(N*127.5+127.5,0,255).round().astype("u1")); print("mean tilt deg",np.degrees(np.arccos(N[...,0][cov>0])).mean())
