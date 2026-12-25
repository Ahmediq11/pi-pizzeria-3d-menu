"""joint refinement: every view is pulled towards the MVS points and its neighbours' depth"""
import sys,os;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from align import *
def back(q,im,st=3):
    z,A=q["z"],q["A"];h,w=z.shape;y,x=np.mgrid[:h:st,:w:st]; Z=z[::st,::st]
    X=((np.stack([x,y,np.ones_like(x)],-1)@np.linalg.inv(A).T)*Z[...,None]-im["tl"])@im["Rl"]
    n=np.cross(np.gradient(X,axis=1),np.gradient(X,axis=0));n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9
    V=im["C"]-X;V/=np.linalg.norm(V,axis=-1,keepdims=True);c=abs((n*V).sum(-1)); m=(q["mask"][::st,::st]>0)&(c>.35)
    return X[m],(c[m]*(.3+np.minimum(q["sup"][::st,::st][m]*5,1)))
L,_,_,ims=frame(); Q=[dict(np.load(f"{SP}/mono2/m{v:02}.npz")) for v in range(12)]
for it in range(int(sys.argv[1])):
    B=[back(Q[v],ims[v]) for v in range(12)]; e=[]
    for v in range(12):
        q=Q[v]; z,A=q["z"],q["A"]; h,w=z.shape; oth=[k for k in range(12) if k!=v and not({k,v}=={2,3})]
        P=np.vstack([L]+[B[k][0] for k in oth]); wt=np.r_[np.full(len(L),2.),np.concatenate([B[k][1]*.5 for k in oth])]
        X=P@ims[v]["Rl"].T+ims[v]["tl"];uv=X@A.T;u=(uv[:,0]/uv[:,2]).astype(int);r_=(uv[:,1]/uv[:,2]).astype(int);d=X[:,2]
        ok=(d>1)&(u>=0)&(u<w)&(r_>=0)&(r_<h);u,r_,d,wt=u[ok],r_[ok],d[ok],wt[ok]
        D=1/z
        for sig,th in ((60,.12),(30,.09),(15,.06),(8,.045)):
            res=1/d-D[r_,u]; mm=abs(res)*d*d; wr=(wt*np.clip(1-(mm/th)**2,0,1)**2).astype("f4")
            n=np.zeros((h,w),"f4");t=np.zeros((h,w),"f4");np.add.at(n,(r_,u),wr);np.add.at(t,(r_,u),(wr*res).astype("f4"))
            D=D+.8*gb(t,sig)/(gb(n,sig)+.05)
        res=abs(1/d-D[r_,u])*d*d; e.append(np.median(res[res<.12])*71.7); q["z"]=(1/D).astype("f4")
    print(it,"median mismatch mm",np.round(e,2),flush=True)
for v in range(12): np.savez(f"{SP}/mono2/m{v:02}.npz",**Q[v])
