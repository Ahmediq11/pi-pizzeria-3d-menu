# Used for the pepperoni scan (see README: Scanning a dish). Run from the project root.
import sys, glob, os, numpy as np, torch, cv2
from PIL import Image
from transformers import SamModel, SamProcessor
S = sys.argv[1]
proc = SamProcessor.from_pretrained("facebook/sam-vit-huge"); model = SamModel.from_pretrained("facebook/sam-vit-huge").eval()
os.makedirs(f"{S}/mask", exist_ok=True)
for f in sorted(glob.glob(f"{S}/pep/*.jpg")):
    im = Image.open(f).convert("RGB")
    small = im.resize((1333, 1000))
    W, H = small.size
    # pizza centre region: probe points on a grid in the lower-middle, keep the ones on pizza-coloured pixels
    pts = [[W*0.5, H*0.55], [W*0.4, H*0.5], [W*0.6, H*0.6]]
    inp = proc(small, input_points=[[pts]], return_tensors="pt")
    with torch.no_grad():
        out = model(**inp, multimask_output=True)
    masks = proc.image_processor.post_process_masks(out.pred_masks, inp["original_sizes"], inp["reshaped_input_sizes"])[0][0].numpy()
    scores = out.iou_scores[0, 0].numpy()
    areas = masks.reshape(3, -1).mean(1)
    print(os.path.basename(f), [f"{a:.2f}/{s:.2f}" for a, s in zip(areas, scores)], flush=True)
    for k in range(3):
        cv2.imwrite(f"{S}/mask/{os.path.basename(f)[:-4]}_{k}.png", masks[k].astype(np.uint8) * 255)
