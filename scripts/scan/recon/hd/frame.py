import numpy as np,sys,os,cv2
SP_=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W=SP_+"/ws"
def ply(path):
    with open(path,"rb") as f:
        P=[];n=0
        while (l:=f.readline().decode().strip())!="end_header":
            if l.startswith("element vertex"): n=int(l.split()[-1])
            elif l.startswith("property"): P.append((l.split()[2],{"float":"f4","double":"f8","uchar":"u1"}[l.split()[1]]))
        return np.frombuffer(f.read(),np.dtype(P),n)
def frame():
    q=np.load(SP_+"/cam.npz"); ims=[{"name":f"{v:02}.jpg","K":q["K"],"Rl":q["R"][v],"tl":q["t"][v],"C":-q["R"][v].T@q["t"][v]} for v in range(12)]
    a=ply(W+"/fused.ply"); L=np.c_[a["x"],a["y"],a["z"]].astype(float); r=np.hypot(L[:,0],L[:,1]); k=(r<4)&(abs(L[:,2])<1.5)
    return L[k],np.c_[a["red"],a["green"],a["blue"]][k],np.c_[a["nx"],a["ny"],a["nz"]][k],ims
