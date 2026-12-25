"""undistort the original 4000x3000 photos straight into the solved cameras (K x1.25)"""
import os,sys;SP=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,SP)
from frame import *
q=np.load(SP_+"/poses.npz"); fx0,fy0=2129.064532,2128.709570; f=2129.0645*(1+q["fk"][0]); k1=q["fk"][1]
y,x=np.mgrid[:3000,:4000].astype("f4"); a=((x+.5)/1.25-.5-1600)/f; b=((y+.5)/1.25-.5-1200)/f; g=1+k1*(a*a+b*b)
mx=((f*a*g+.5)/fx0*2660+2000-.5).astype("f4"); my=((f*b*g+.5)/fy0*2660+1500-.5).astype("f4")
for v in range(12):
    o=cv2.remap(cv2.imread(f"X:/LLM/scan-work/pepperoni/images/{v:02}.jpg"),mx,my,cv2.INTER_LANCZOS4); cv2.imwrite(f"{SP}/full/{v:02}.png",o,[16,1])
    r=cv2.imread(f"{W}/images/{v:02}.jpg"); s=cv2.resize(o,(3200,2400),interpolation=cv2.INTER_AREA); c=np.s_[800:1700,1000:2200]
    G=lambda i:cv2.cvtColor(i[c],6).astype("f4"); sh,_=cv2.phaseCorrelate(G(r),G(s)); lap=lambda i:cv2.Laplacian(cv2.cvtColor(i,6),cv2.CV_32F).std()
    print(v,"diff",round(float(abs(r[c].astype(int)-s[c]).mean()),2),"shift",np.round(sh,3),flush=True)
