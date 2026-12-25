import sys,os;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
from scipy.optimize import least_squares
from scipy.sparse import coo_matrix
from scipy.spatial.transform import Rotation as Ro
_,_,_,ims=frame(); q=np.load(SP+"/matches.npz"); K=ims[0]["K"]; px=[q[f"p{v}"] for v in range(12)]
pairs=[k for k in q.files if "_" in k]
# tracks by union-find
off=np.cumsum([0]+[len(p) for p in px]); par=np.arange(off[-1])
def fd(a):
    while par[a]!=a: par[a]=par[par[a]];a=par[a]
    return a
# epipolar prefilter per pair
for k in pairs:
    a,b=map(int,k.split("_"));m=q[k]
    if len(m)<12: continue
    Fm,i=cv2.findEssentialMat(px[a][m[:,0]].astype(float),px[b][m[:,1]].astype(float),K,cv2.USAC_MAGSAC,.999,2.0)
    i=i.ravel()>0; print(k,len(m),"->",i.sum())
    if i.sum()<15: continue
    for x,y in m[i]: 
        r,s=fd(off[a]+x),fd(off[b]+y)
        if r!=s: par[r]=s
T={}
for i in range(off[-1]): T.setdefault(fd(i),[]).append(i)
cam=np.searchsorted(off,np.arange(off[-1]),"right")-1
tr=[t for t in T.values() if len(t)>1 and len(set(cam[t]))==len(t)]
ci=np.concatenate([cam[t] for t in tr]);pi=np.repeat(np.arange(len(tr)),[len(t) for t in tr]);ob=np.concatenate([[px[cam[i]][i-off[cam[i]]] for i in t] for t in tr])
print("tracks",len(tr),"obs",len(ci),"per cam",np.bincount(ci,minlength=12))
R0=np.array([i["Rl"] for i in ims]);t0=np.array([i["tl"] for i in ims])
def tri(R,t,ci,pi,ob,n):
    P=np.einsum("ij,njk->nik",K,np.concatenate([R,t[...,None]],2)); A=np.zeros((n,4,4))
    for r in (0,1):
        l=ob[:,r:r+1]*P[ci,2]-P[ci,r]; l/=np.linalg.norm(l,axis=1,keepdims=True); np.add.at(A,pi,l[:,:,None]*l[:,None])
    e,V=np.linalg.eigh(A); X=V[:,:,0]; return X[:,:3]/X[:,3:]
fr=[v for v in range(12) if v!=0]    # view 0 fixed; scale held by a prior on well-posed views
def unpack(x):
    R=R0.copy();t=t0.copy(); c=x[:66].reshape(11,6); R[fr]=Ro.from_rotvec(c[:,:3]).as_matrix()@R0[fr]; t[fr]=t0[fr]+c[:,3:]; return R,t,x[68:].reshape(-1,3)
good=[fr.index(v) for v in (1,2,3,4,11,10)]
def proj(R,t,X,fk):
    Y=np.einsum('nij,nj->ni',R[ci],X[pi])+t[ci]; u=Y[:,:2]/Y[:,2:]; r2=(u**2).sum(1,keepdims=True); return K[0,0]*(1+fk[0])*u*(1+fk[1]*r2)+K[:2,2]
X=tri(R0,t0,ci,pi,ob,len(tr)); X=np.where(np.isfinite(X)&(abs(X)<4),X,0)
X[:,2]=np.clip(X[:,2],-.4,1.2)
c6=np.zeros(68)
for rnd,fs in enumerate((8,3,2,1.5)):
    x0=np.r_[c6,X.ravel()]; w0=20.
    def res(x):
        R,t,X=unpack(x); return np.r_[((proj(R,t,X,x[66:68])-ob)).ravel(), (x[:66].reshape(11,6)[good]*(3 if rnd<1 else .3)).ravel()]
    m=len(ci); rr,cc=[],[]
    for a in range(m):
        cols=[66,67]+[68+3*pi[a]+k for k in range(3)]+([6*fr.index(ci[a])+k for k in range(6)] if ci[a] else [])
        for k in cols: rr+= [2*a,2*a+1]; cc+=[k,k]
    for j,g in enumerate(good):
        for k in range(6): rr.append(2*m+6*j+k); cc.append(6*g+k)
    Js=coo_matrix((np.ones(len(rr)),(rr,cc)),shape=(2*m+36,len(x0)))
    s=least_squares(res,x0,jac_sparsity=Js,loss="soft_l1",f_scale=fs,x_scale="jac",method="trf",max_nfev=25,tr_solver="lsmr")
    R,t,X=unpack(s.x); c6=s.x[:68]; e=np.linalg.norm(proj(R,t,X,s.x[66:68])-ob,axis=1); print("round",rnd,"median err %.2f"%np.median(e),"per cam",[round(float(np.median(e[ci==v])),1) for v in range(12)],flush=True)
    keep=e<max(4*fs,6); cnt=np.bincount(pi[keep],minlength=len(X)); keep&=cnt[pi]>1; u,pi2=np.unique(pi[keep],return_inverse=True); ci,ob,pi,X=ci[keep],ob[keep],pi2,X[u]
print("focal,k1",c6[66:68]);print("final obs per cam",np.bincount(ci,minlength=12),"pts",len(X)); print("shift",np.round(np.linalg.norm(t-t0,axis=1),3))
np.savez(SP+"/poses.npz",R=R,t=t,X=X,fk=c6[66:68],vis=np.array([np.bincount(pi[ci==v],minlength=len(X)) for v in range(12)])>0)
