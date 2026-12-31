"""Experimental pre-event footprint segmentation, xBD subset."""
from pathlib import Path
import json
import numpy as np
import cv2
import torch
from torch import nn

HERE = Path(__file__).parent


def block(i, o):
    return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(),
                         nn.Conv2d(o, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU())


class Footprints(nn.Module):
    def __init__(self):
        super().__init__()
        self.down = nn.MaxPool2d(2)
        self.a, self.b, self.c = block(3, 12), block(12, 24), block(24, 48)
        self.d, self.e = block(72, 24), block(36, 12)
        self.head = nn.Conv2d(12, 1, 1)

    def forward(self, x):
        def merge(deep, skip):
            return torch.cat([nn.functional.interpolate(deep, size=skip.shape[-2:]), skip], 1)
        a = self.a(x)
        b = self.b(self.down(a))
        c = self.c(self.down(b))
        return self.head(self.e(merge(self.d(merge(c, b)), a)))[:, 0]


def load_data(path):
    from io import BytesIO
    import pyarrow.parquet as pq
    from PIL import Image
    images, targets = [], []
    for batch in pq.ParquetFile(path).iter_batches(4, columns=["t1_image","t1_mask"]):
        for row in batch.to_pylist():
            x, y = [np.asarray(Image.open(BytesIO(row[k]["bytes"]))) for k in ("t1_image","t1_mask")]
            images.append(cv2.resize(x, (256,256), interpolation=cv2.INTER_AREA))
            targets.append(cv2.resize(y, (256,256), interpolation=cv2.INTER_NEAREST)>0)
    return torch.tensor(np.stack(images)).permute(0,3,1,2).float()/255, torch.tensor(np.stack(targets)).float()


def train(train_path, test_path):
    torch.manual_seed(17)
    cv2.setNumThreads(1)
    x, y = load_data(train_path)
    print(len(x),y.mean(),flush=True)
    model = Footprints().to(memory_format=torch.channels_last)
    opt = torch.optim.Adam(model.parameters(), lr=.003)
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(5.))
    history = []
    for epoch in range(12):
        total = 0.
        for ids in torch.randperm(len(x)).split(6):
            batch = x[ids].contiguous(memory_format=torch.channels_last)
            target = y[ids]
            if torch.rand(1).item() < .5:
                batch, target = batch.flip(-1), target.flip(-1)
            opt.zero_grad()
            loss = criterion(model(batch), target)
            loss.backward()
            opt.step()
            total += loss.item()*len(ids)
        history.append(round(total/len(x),5))
        print(epoch, history[-1],flush=True)
    model.eval()
    a,b = load_data(test_path)
    with torch.no_grad():
        prob = torch.cat([model(i.contiguous(memory_format=torch.channels_last)).sigmoid() for i in a.split(6)])
    pred = prob >= .65
    counts = torch.bincount((2*b.long()+pred.long()).flatten(),minlength=4).tolist()
    print(counts,flush=True)
    np.savez_compressed(HERE/'footprints.npz', **{k:v.cpu().numpy() for k,v in model.state_dict().items()})
    (HERE/'footprints.json').write_text(json.dumps(dict(train=len(x),test=len(a),loss=history,counts=counts,threshold=.65), indent=2))


if __name__ == "__main__":
    import sys
    train(*sys.argv[1:])


def load_model():
    model = Footprints()
    with np.load(HERE/'footprints.npz', allow_pickle=False) as weights:
        model.load_state_dict({k:torch.from_numpy(weights[k]) for k in weights.files})
    return model.eval()


def batch_review(before, after, model):
    """Return candidates in image pixel coordinates. No reference labels at inference."""
    from modules.change_detection.buildings import score
    if before.shape != after.shape or before.ndim!=3 or before.shape[-1]!=3:
        raise ValueError("Choose matching RGB grids.")
    h,w=before.shape[:2]
    if min(h,w)<256 or max(h,w)>2048:
        raise ValueError("Use aligned 256–2048 pixel aerial images at xBD-like resolution.")
    if np.array_equal(before,after):
        raise ValueError("Two independent dates are required.")
    small = cv2.resize(before,(w//4,h//4),interpolation=cv2.INTER_AREA)
    with torch.inference_mode():
        prob = model(torch.from_numpy(small).permute(2,0,1)[None].float()/255).sigmoid()[0].numpy()
    mask = (cv2.resize(prob,(w,h))>=.65).astype("uint8")
    n,ids,stats,_=cv2.connectedComponentsWithStats(mask)
    overlay=after.copy()
    rows=[]
    for i,(x,y,width,height,area) in enumerate(stats[1:].tolist(),1):
        if area<300 or min(width,height)<16 or max(width,height)>180:
            continue
        box=np.s_[y:y+height,x:x+width]
        if min(im[box].mean(2).std() for im in (before,after))<4:
            continue
        s=score(before[box],after[box])
        label="Check damage" if s>=.75 else "Uncertain" if s>=.25 else "Weak signal"
        color=(255,76,55) if s>=.75 else (255,204,52) if s>=.25 else (44,210,207)
        cv2.rectangle(overlay,(x,y),(x+width-1,y+height-1),color,2)
        cv2.putText(overlay,str(i),(x,max(11,y-2)),cv2.FONT_HERSHEY_SIMPLEX,.42,color,1)
        rows.append(dict(id=i,x=x,y=y,width=width,height=height,score=round(s,4),review=label))
    return overlay,mask,sorted(rows,key=lambda r:-r['score'])
