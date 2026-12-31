"""Binary screening on a single aligned, tightly cropped building pair."""
import json
from pathlib import Path

import cv2
import numpy as np


def features(a, b):
    channels = []
    for img in (a, b):
        rgb = cv2.resize(img, (48, 48), interpolation=cv2.INTER_AREA).astype(float)
        gray = rgb.mean(2)
        edge = np.abs(cv2.Laplacian(gray, cv2.CV_64F))
        channels.append(np.dstack([rgb, gray, edge, rgb.max(2)-rgb.min(2)]).reshape(-1, 6))
    x, y = channels
    out = []
    for z in (x, y, y-x, abs(y-x)):
        out.extend([z.mean(0), z.std(0), *np.percentile(z, [10, 90], axis=0)])
    out.append(((x-x.mean(0))*(y-y.mean(0))).mean(0)/(x.std(0)*y.std(0)+1))
    return np.concatenate(out)


def score(a, b):
    model = json.loads(Path(__file__).with_name("xbd.json").read_text())
    logit = features(a, b) @ model["weights"] + model["bias"]
    return float(1 / (1 + np.exp(-np.clip(logit, -40, 40))))


def samples(path):
    import pyarrow.parquet as pq
    from PIL import Image
    from io import BytesIO

    for batch in pq.ParquetFile(path).iter_batches(4):
        for row in batch.to_pylist():
            def read(key):
                return np.asarray(Image.open(BytesIO(row[key]["bytes"])))
            a, b, mask = map(read, ("t1_image", "t2_image", "t2_mask"))
            n, ids, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype("uint8"))
            for i, (x, y, w, h, area) in enumerate(stats[1:], 1):
                if min(w, h) < 16 or area < 300 or max(w, h) > 180:
                    continue
                box = np.s_[y:y+h, x:x+w]
                classes = np.unique(mask[box][ids[box] == i])
                if len(classes) == 1 and classes[0] in (1, 2, 3, 4):
                    yield features(a[box], b[box]), int(classes[0] >= 3)


if __name__ == "__main__":
    import sys
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import classification_report

    train, test = sys.argv[1:]
    x, y = zip(*samples(train))
    scaler = StandardScaler().fit(x)
    clf = LogisticRegression(C=.1, class_weight="balanced", max_iter=1000)
    clf.fit(scaler.transform(x), y)
    weights = clf.coef_[0] / scaler.scale_
    bias = clf.intercept_[0] - weights @ scaler.mean_
    xx, yy = zip(*samples(test))
    print("Training crops", len(y))
    print(classification_report(yy, np.asarray(xx) @ weights + bias >= 0, digits=3))
    Path(__file__).with_name("xbd.json").write_text(json.dumps(
        dict(weights=weights.tolist(), bias=bias), indent=2))
