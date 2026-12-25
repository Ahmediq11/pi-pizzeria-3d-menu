import torch,cv2,numpy as np,os,time
from PIL import Image
from transformers import AutoImageProcessor,AutoModelForDepthEstimation
M="depth-anything/Depth-Anything-V2-Large-hf"
os.environ["HF_HUB_OFFLINE"]="1"
p=AutoImageProcessor.from_pretrained(M);m=AutoModelForDepthEstimation.from_pretrained(M).eval()
W="X:/LLM/scan-work/pepperoni/dense/"
for n in (0,2,4,5,6,7,8,9,10,11,1,3):
    out=f"mono/{n:02}.npz"
    if os.path.exists(out): continue
    t=time.time()
    i=cv2.imread(W+f"images/{n:02}.jpg")[...,::-1];k=cv2.imread(W+f"masks/{n:02}.jpg.png",0)
    ys,xs=np.where(k>127);x0,x1,y0,y1=max(xs.min()-120,0),min(xs.max()+120,3200),max(ys.min()-120,0),min(ys.max()+120,2400)
    c=Image.fromarray(i[y0:y1,x0:x1].copy());w=924;h=round(w*(y1-y0)/(x1-x0)/14)*14
    with torch.no_grad(): d=m(**p(images=c,return_tensors="pt",size={"height":h,"width":w},keep_aspect_ratio=False)).predicted_depth[0].numpy()
    np.savez(out,d=d.astype("f4"),box=[x0,y0,x1,y1]);print(n,d.shape,d.min(),d.max(),round(time.time()-t),flush=True)
