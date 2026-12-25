import sys,os;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
from scipy.spatial.transform import Rotation as Ro
q=np.load(SP+"/poses.npz"); K=np.array([[2129.0645,0,1600],[0,2129.0645,1200],[0,0,1.]]); f0=K[0,0]; f=f0*(1+q["fk"][0]);k1=q["fk"][1]
D=SP+"/ws"; [os.makedirs(D+"/"+d,exist_ok=True) for d in("images","masks","sparse","stereo/depth_maps","stereo/normal_maps","stereo/consistency_graphs")]
y,x=np.mgrid[:2400,:3200].astype("f4"); a,b=(x-1600)/f,(y-1200)/f; g=1+k1*(a*a+b*b); mx=(f*a*g+1600).astype("f4");my=(f*b*g+1200).astype("f4")
for v in range(12):
    n=f"{v:02}.jpg"; cv2.imwrite(D+"/images/"+n,cv2.remap(cv2.imread(W+"/dense/images/"+n),mx,my,cv2.INTER_CUBIC),[1,96])
    k=cv2.imread(W+f"/dense/masks/{n}.png",0); cv2.imwrite(D+f"/masks/{n}.png",cv2.remap(k,mx,my,1))
    z=np.load(f"{SP}/mono/{v:02}.npz"); d=z["d"]; x0,y0,x1,y1=z["box"]; h,w=d.shape; sx,sy=w/(x1-x0),h/(y1-y0)
    X=cv2.resize(mx[y0:y1,x0:x1],(w,h),interpolation=cv2.INTER_AREA);Y=cv2.resize(my[y0:y1,x0:x1],(w,h),interpolation=cv2.INTER_AREA)
    os.makedirs(SP+"/mono2",exist_ok=True); np.savez(f"{SP}/mono2/{v:02}.npz",d=cv2.remap(d,((X-x0)*sx-.5).astype("f4"),((Y-y0)*sy-.5).astype("f4"),1,borderMode=cv2.BORDER_REPLICATE),box=z["box"])
R,t,X,vis=q["R"],q["t"],q["X"],q["vis"]
open(D+"/sparse/cameras.txt","w").write(f"1 PINHOLE 3200 2400 {f} {f} 1600 1200\n")
fi=open(D+"/sparse/images.txt","w"); idx=np.full((12,len(X)),-1)
for v in range(12):
    Q=Ro.from_matrix(R[v]).as_quat(); j=np.where(vis[v])[0]; idx[v,j]=np.arange(len(j)); c=X[j]@R[v].T+t[v]; u=c[:,:2]/c[:,2:]*f+[1600,1200]
    fi.write(f"{v+1} {Q[3]} {Q[0]} {Q[1]} {Q[2]} {t[v][0]} {t[v][1]} {t[v][2]} 1 {v:02}.jpg\n"+" ".join(f"{a:.2f} {b:.2f} {k+1}" for (a,b),k in zip(u,j))+"\n")
fi.close()
with open(D+"/sparse/points3D.txt","w") as o:
    for k in range(len(X)): o.write(f"{k+1} {X[k][0]} {X[k][1]} {X[k][2]} 200 200 200 1.0 "+" ".join(f"{v+1} {idx[v,k]}" for v in range(12) if vis[v,k])+"\n")
open(D+"/stereo/patch-match.cfg","w").write("".join(f"{v:02}.jpg\n__auto__, 8\n" for v in range(12))); open(D+"/stereo/fusion.cfg","w").write("".join(f"{v:02}.jpg\n" for v in range(12)))
np.savez(SP+"/cam.npz",K=np.array([[f,0,1600],[0,f,1200],[0,0,1]]),R=R,t=t,X=X)
