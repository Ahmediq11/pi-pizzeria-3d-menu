"""bake.py mesh.npz out.jpg [size]: project the 12 photos onto the mesh UVs"""
import sys,os,time;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
def texels(M,S):
    """position+normal of every texel (rasterise UV triangles, vectorised by size class)"""
    v,f,uv,vn=M["v"],M["f"],M["uv"],M["vn"]    # uv per corner (F,3,2), vn per corner (F,3,3)
    t=uv*S-0.5; t[...,1]=S-1-(uv[...,1]*S-0.5)
    lo=np.floor(t.min(1)-.8).astype(int); hi=np.ceil(t.max(1)+.8).astype(int); sz=(hi-lo+1).max(1)
    pos=np.zeros((S,S,3),"f4");nor=np.zeros((S,S,3),"f4");cov=np.full((S,S),9.,"f4")
    a,b,c=t[:,0],t[:,1],t[:,2]; den=(b[:,1]-c[:,1])*(a[:,0]-c[:,0])+(c[:,0]-b[:,0])*(a[:,1]-c[:,1]); den[abs(den)<1e-9]=1e-9
    edges=[0,4,6,8,12,18,28,50,100,300,5000]
    for e0,e1 in zip(edges,edges[1:]):
        I=np.where((sz>e0)&(sz<=e1))[0]
        k=min(e1,int(sz[I].max())) if len(I) else 0
        for J in np.array_split(I,max(1,len(I)*k*k//1500000+1)) if len(I) else []:
            yy,xx=np.mgrid[:k,:k]; x=lo[J,0][:,None]+xx.ravel(); y=lo[J,1][:,None]+yy.ravel()
            w0=((b[J,1]-c[J,1])[:,None]*(x-c[J,0][:,None])+(c[J,0]-b[J,0])[:,None]*(y-c[J,1][:,None]))/den[J][:,None]
            w1=((c[J,1]-a[J,1])[:,None]*(x-c[J,0][:,None])+(a[J,0]-c[J,0])[:,None]*(y-c[J,1][:,None]))/den[J][:,None]
            w=np.stack([w0,w1,1-w0-w1],-1); out=np.maximum(-w.min(-1),0)
            ok=(out<.35)&(x>=0)&(x<S)&(y>=0)&(y<S); j,n=np.where(ok)
            W3=np.clip(w[j,n],0,1);W3/=W3.sum(-1,keepdims=True); X,Y,O=x[j,n],y[j,n],out[j,n]
            o=np.argsort(-O); j,W3,X,Y,O=j[o],W3[o],X[o],Y[o],O[o]
            better=O<=cov[Y,X]; j,W3,X,Y,O=j[better],W3[better],X[better],Y[better],O[better]
            pos[Y,X]=(v[f[J[j]]]*W3[...,None]).sum(1); nor[Y,X]=(vn[J[j]]*W3[...,None]).sum(1); cov[Y,X]=O
    return pos,nor,cov<9
def main(mesh,out,S=4096):
    """two-band blend: colour from all good views, fine detail from the single best one (no averaging blur)"""
    M=dict(np.load(mesh)); t0=time.time(); pos,nor,cov=texels(M,S); print("texels",cov.mean(),time.time()-t0,flush=True)
    P=pos[cov];Nn=nor[cov]; del pos,nor; Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-9
    v,f=M["v"],M["f"]; e=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)/2; del M
    rng=np.random.default_rng(0); fi=rng.choice(len(f),5000000,p=e/e.sum()); r=rng.random((len(fi),2)).astype("f4"); fl=r.sum(1)>1; r[fl]=1-r[fl]
    Q=v[f[fi,0]]+r[:,:1]*(v[f[fi,1]]-v[f[fi,0]])+r[:,1:]*(v[f[fi,2]]-v[f[fi,0]]); del r,fi
    _,_,_,ims=frame(); n=len(P); lo=np.zeros((n,3),"f4");hi=np.zeros((n,3),"f4");tl=np.zeros(n,"f4");th=np.zeros(n,"f4");bw=np.zeros(n,"f4")
    cblur=cv2.GaussianBlur(cov.astype("f4"),(0,0),9)
    for k,im in enumerate(ims):
        if k==3: continue
        I=cv2.imread(f"{SP}/full/{k:02}.png").astype("f4"); h,w=I.shape[:2]; B=cv2.GaussianBlur(I,(0,0),7); K=im["K"].copy(); K[:2]*=1.25; K[:2,2]+=.125
        A=(K@np.c_[im["Rl"],im["tl"]]).astype("f4")
        def pr(X): u=X@A[:,:3].T+A[:,3]; return u[:,0]/u[:,2],u[:,1]/u[:,2],u[:,2]
        G=5; a,b,d=pr(Q); ia=(a/G).astype(int);ib=(b/G).astype(int); H2,W2=h//G,w//G; ok=(ia>=0)&(ia<W2)&(ib>=0)&(ib<H2)
        zb=np.full(H2*W2,1e9,"f4"); np.minimum.at(zb,ib[ok]*W2+ia[ok],d[ok]); zb=cv2.erode(zb.reshape(H2,W2),np.ones((3,3))); del a,b,d,ia,ib,ok
        km=cv2.imread(W+f"/masks/{k:02}.jpg.png",0); cc=max(cv2.findContours((km>127).astype("u1"),0,2)[0],key=cv2.contourArea); km=cv2.drawContours(km*0,[cc],-1,255,-1); hu=cv2.drawContours(km*0,[cv2.convexHull(cc)],-1,255,-1); hu[int(np.where(km>0)[0].mean()):]=0; km=cv2.blur(cv2.erode(np.maximum(km,hu),np.ones((13,13),"u1")),(9,9))
        W_=np.empty(n,"f4"); Vv=np.empty(n,"f4")
        def smp(J):
            x,y,d=pr(P[J]); L=len(x); pad=-L%30000; X=np.pad(x,(0,pad)).reshape(-1,30000); Y=np.pad(y,(0,pad)).reshape(-1,30000)
            return x,y,d,lambda img,q=1.,it=cv2.INTER_LINEAR: cv2.remap(img,X/q,Y/q,it,borderValue=0).reshape(X.size,-1)[:L]
        for s in range(0,n,1500000):
            J=slice(s,s+1500000); x,y,d,S_=smp(J)
            near=S_(zb,G,cv2.INTER_NEAREST)[:,0]; vd=im["C"].astype("f4")-P[J]; vd/=np.linalg.norm(vd,axis=1,keepdims=True); cs=(vd*Nn[J]).sum(1)
            vis=S_(km,1.25)[:,0]/255*np.clip(1-(d-near-.022)/.03,0,1); ed=(x>8)&(x<w-9)&(y>8)&(y<h-9)
            W_[J]=np.clip(cs,.02,1)**3*(vis**2+1e-3)*ed*(4.6/d)**2*np.where(S_(B).min(1)>235,.3,1); Vv[J]=vis*ed
        # choose the best photo per patch, not per texel: otherwise the source flickers and leaves speckles
        g=np.zeros((S,S),"f4"); g[cov]=W_; g=cv2.GaussianBlur(g,(0,0),9)/np.maximum(cblur,1e-3); Ws=np.minimum(g[cov],W_*3+1e-6)*(Vv**2+1e-3); del g
        for s in range(0,n,1500000):
            J=slice(s,s+1500000); _,_,_,S_=smp(J); ww=Ws[J]; c=S_(I,1.,cv2.INTER_CUBIC); b=S_(B)
            wl=ww**3+1e-20; wh=ww**9+1e-30; lo[J]+=b*wl[:,None]; tl[J]+=wl; hi[J]+=(c-b)*wh[:,None]; th[J]+=wh; bw[J]=np.maximum(bw[J],ww)
        print(k,round(time.time()-t0),flush=True)
    acc=lo/tl[:,None]+hi/th[:,None]; tot=np.ones(n,"f4"); del lo,hi,P,Nn,Q
    col=np.clip(acc/np.maximum(tot,1e-30)[:,None],0,255); T=np.zeros((S,S,3),"f4"); T[cov]=col; C=cov.astype("u1")
    q=np.zeros((S,S),"f4"); q[cov]=bw; cv2.imwrite(out+".conf.png",np.clip(np.sqrt(q)*255,0,255).astype("u1"))
    for _ in range(10):                                # bleed past the island borders
        d=cv2.dilate(C,np.ones((3,3),"u1")); n=(d>0)&(C==0); b=cv2.blur(T,(3,3)); k=cv2.blur(C.astype("f4"),(3,3)); T[n]=(b/np.maximum(k,1e-6)[...,None])[n]; C=d
    T[C==0]=T[cov].mean(0); cv2.imwrite(out,np.clip(T,0,255).astype("u1"),[16,1]); np.save(out+".cov.npy",cov); print("done",time.time()-t0)
if __name__=="__main__": main(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 2048)
