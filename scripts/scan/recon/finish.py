"""finish.py <project slug>: scan mesh + baked colour -> assets/textures/<slug>/ (metres, front towards the viewer)"""
import sys,os;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
import json,cv2,numpy as np
slug=sys.argv[1]; U=0.33/4.6; ROT=np.radians(90-177); OUT=f"assets/textures/{slug}"; Rt=2.92*U
M=np.load(SP+"/lo.npz"); c,s=np.cos(ROT),np.sin(ROT); Rz=np.array([[c,-s,0],[s,c,0],[0,0,1]])
v=M["v"]@Rz.T*U; v[:,2]-=v[:,2].min()
o=v[v[:,2]<.012]; hull=cv2.convexHull(o[:,:2].astype("f4"))[:,0]; (cx,cy),r=cv2.minEnclosingCircle(hull); v[:,0]-=cx; v[:,1]-=cy; print("outline r cm",r*100,"height cm",v[:,2].max()*100)
np.savez_compressed(OUT+"/scan_mesh.npz",v=v.astype("f4"),f=M["f"].astype("u4"),uv=M["uv"].astype("f4"))
a=cv2.imread(SP+"/albedo.jpg"); cv2.imwrite(OUT+"/albedo.jpg",a,[1,93])
# gloss: baked dough is matt, oil / cheese / olives / pepperoni shine
b=cv2.cvtColor(cv2.GaussianBlur(cv2.resize(a,(1024,1024),interpolation=cv2.INTER_AREA),(0,0),2),cv2.COLOR_BGR2HSV).astype("f4")
h,sa,va=b[...,0],b[...,1]/255,b[...,2]/255; dough=np.clip((h-13)/6,0,1)*np.clip((32-h)/4,0,1)*np.clip((sa-.33)/.15,0,1)*np.clip((va-.5)/.2,0,1)
ro=cv2.GaussianBlur((.56+.3*dough).astype("f4"),(0,0),2); mr=np.zeros((1024,1024,3),"u1"); mr[...,1]=(ro*255).astype("u1"); cv2.imwrite(OUT+"/rough.png",mr)   # glTF: G = roughness, B = metallic
# tray, seen from above: spun-metal rings and the pizza's contact shadow
n=1024; g=(np.arange(n)+.5)/n*2-1; X,Y=np.meshgrid(g*(Rt+.0012),-g*(Rt+.0012)); R=np.hypot(X,Y); rng=np.random.default_rng(3)
ring=cv2.GaussianBlur(rng.normal(size=(1,4000)).astype("f4"),(0,0),1.2)[0]; t=np.interp(R/Rt*3000,np.arange(4000),ring); t=t/t.std()
m=np.zeros((n,n),"u1"); P=v[:,:2]; pu=((P[:,0]/((Rt+.0012))+1)/2*n).astype(int);pv=((1-P[:,1]/((Rt+.0012)))/2*n).astype(int); m[pv,pu]=1; k=max(cv2.findContours(cv2.morphologyEx(m,3,np.ones((9,9),"u1")),0,2)[0],key=cv2.contourArea); m=cv2.drawContours(m*0,[k],-1,1,-1)
d=cv2.distanceTransform(1-m,2,5)*(2*(Rt+.0012)/n); sh=1-.42*np.exp(-d/.007)-.2*np.exp(-d/.03)
tr=(np.array([204,200,198])[None,None]*(sh*(1+.035*t))[...,None]); cv2.imwrite(OUT+"/tray.jpg",np.clip(tr,0,255).astype("u1"),[1,88])
json.dump({"source":"scan-mesh","diameter_m":.33,"tray_radius_m":Rt},open(OUT+"/model.json","w"),indent=1)
