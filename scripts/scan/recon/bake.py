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
        for J in np.array_split(I,max(1,len(I)*k*k//4000000+1)) if len(I) else []:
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
def main(mesh,out,S=2048):
    M=dict(np.load(mesh)); t0=time.time(); pos,nor,cov=texels(M,S); print("texels",cov.mean(),time.time()-t0,flush=True)
    P=pos[cov];Nn=nor[cov];Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-9
    # dense surface samples for the occlusion buffers
    v,f=M["v"],M["f"]; e=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)/2
    rng=np.random.default_rng(0); fi=rng.choice(len(f),6000000,p=e/e.sum()); r=rng.random((len(fi),2)); fl=r.sum(1)>1; r[fl]=1-r[fl]
    Q=v[f[fi,0]]+r[:,:1]*(v[f[fi,1]]-v[f[fi,0]])+r[:,1:]*(v[f[fi,2]]-v[f[fi,0]])
    _,_,_,ims=frame(); acc=np.zeros((len(P),3),"f8"); tot=np.zeros(len(P)); best=np.zeros(len(P)); bw=np.zeros(len(P))
    for n,im in enumerate(ims):
        if n in(3,): continue                       # same shot as 02
        I=cv2.imread(W+"/images/"+im["name"]).astype("f4"); h,w=I.shape[:2]; B=cv2.resize(I,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
        def pr(X):
            c=X@im["Rl"].T+im["tl"]; u=c@im["K"].T; return u[:,0]/u[:,2],u[:,1]/u[:,2],c[:,2]
        G=2; a,b,d=pr(Q); ia=(a/G/2).astype(int);ib=(b/G/2).astype(int); H2,W2=h//(2*G),w//(2*G); ok=(ia>=0)&(ia<W2)&(ib>=0)&(ib<H2)
        zb=np.full(H2*W2,1e9); np.minimum.at(zb,ib[ok]*W2+ia[ok],d[ok]); zb=zb.reshape(H2,W2).astype("f4")
        zb=cv2.erode(zb,np.ones((3,3)))
        x,y,d=pr(P); X=x.astype("f4").reshape(1,-1);Y=y.astype("f4").reshape(1,-1)
        def S_(img,k=1.,it=cv2.INTER_LINEAR,bv=0):   # remap has a 32k limit
            o=[cv2.remap(img,X[:,s:s+30000]/k,Y[:,s:s+30000]/k,it,borderValue=bv) for s in range(0,X.shape[1],30000)]; return np.concatenate(o,1)[0]
        near=S_(zb,2*G,cv2.INTER_NEAREST); vd=im["C"]-P; vd/=np.linalg.norm(vd,axis=1,keepdims=True); cs=(vd*Nn).sum(1)
        km=cv2.imread(W+f"/masks/{n:02}.jpg.png",0); cc=max(cv2.findContours((km>127).astype("u1"),0,2)[0],key=cv2.contourArea); km=cv2.drawContours(km*0,[cc],-1,255,-1); hu=cv2.drawContours(km*0,[cv2.convexHull(cc)],-1,255,-1); hu[int(np.where(km>0)[0].mean()):]=0; km=cv2.blur(cv2.erode(np.maximum(km,hu),np.ones((13,13),"u1")),(9,9))
        vis=S_(km)/255*np.clip(1-(d-near-.035)/.03,0,1); ed=(x>8)&(x<w-9)&(y>8)&(y<h-9)
        ww=np.clip(cs,0.02,1)**5*(vis**2+1e-5)*ed*(4.6/d)**2
        c=S_(I,1.,cv2.INTER_CUBIC); lum=c.max(1); ww=ww*np.where(c.min(1)>235,.25,1)   # clipped highlights
        acc+=c*(ww**2)[:,None]; tot+=ww**2; bw=np.maximum(bw,ww)
    col=np.clip(acc/np.maximum(tot,1e-30)[:,None],0,255); T=np.zeros((S,S,3),"f4"); T[cov]=col; C=cov.astype("u1")
    q=np.zeros((S,S),"f4"); q[cov]=bw; cv2.imwrite(out+".conf.png",np.clip(np.sqrt(q)*255,0,255).astype("u1"))
    for _ in range(10):                                # bleed past the island borders
        d=cv2.dilate(C,np.ones((3,3),"u1")); n=(d>0)&(C==0); b=cv2.blur(T,(3,3)); k=cv2.blur(C.astype("f4"),(3,3)); T[n]=(b/np.maximum(k,1e-6)[...,None])[n]; C=d
    T[C==0]=T[cov].mean(0); cv2.imwrite(out,np.clip(T,0,255).astype("u1"),[cv2.IMWRITE_JPEG_QUALITY,95]); np.save(out+".cov.npy",cov); print("done",time.time()-t0)
if __name__=="__main__": main(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 2048)
