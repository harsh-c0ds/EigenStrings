"""Two-hand inference with OpenCV DNN and the bundled MediaPipe TFLite models.
The Windows path needs no MediaPipe native DLL or online model download.
"""

import zipfile

import cv2
import numpy as np

from config import ROOT, H, W


def anchors():
    # Order is row, column, anchor on each feature map.
    grids = []
    for cells, copies in ((24, 2), (12, 6)):
        xy = np.indices((cells, cells), dtype=np.float32)[::-1].reshape(2, -1).T
        grids.append(np.repeat((xy + 0.5) * (192 / cells), copies, axis=0))
    return np.vstack(grids)


CENTERS = anchors()


class OpenCVHands:
    def __init__(self):
        self.cached = []
        self.gray = None
        self.age = 0
        with zipfile.ZipFile(ROOT / "assets" / "hands.task") as task:

            def load(name):
                return cv2.dnn.readNetFromTFLite(
                    np.frombuffer(task.read(name + ".tflite"), np.uint8)
                )

            self.palm = load("hand_detector")
            self.landmarks = load("hand_landmarks_detector")

    @staticmethod
    def infer(net, patch, outputs):
        net.setInput(cv2.dnn.blobFromImage(patch, scalefactor=1 / 255.0))
        return net.forward(outputs)

    def regions(self, rgb):
        h, w = rgb.shape[:2]
        ratio = 192 / max(h, w)
        pad = np.float32([(192 - w * ratio) / 2, (192 - h * ratio) / 2])
        matrix = np.float32([[ratio, 0, pad[0]], [0, ratio, pad[1]]])
        patch = cv2.warpAffine(rgb, matrix, (192, 192))
        boxes, logits = self.infer(self.palm, patch, ["Identity", "Identity_1"])
        scores = 1 / (1 + np.exp(-np.clip(logits.ravel(), -50, 50)))
        ids = np.flatnonzero(scores > 0.35)
        if not len(ids):
            return
        rows = boxes[0, ids].copy()
        rows[:, :2] += CENTERS[ids]
        rows[:, 4:] += np.tile(CENTERS[ids], 7)
        order = np.argsort(scores[ids])[::-1]
        for _ in range(4):
            if not len(order):
                break
            # Weighted non-maximum suppression reduces anchor jitter.
            lead = rows[order[0]]
            size = rows[order, 2:4]
            overlap = np.minimum(
                np.minimum(size, lead[2:4]),
                (lead[2:4] + size) / 2 - np.abs(rows[order, :2] - lead[:2]),
            )
            inter = np.prod(np.maximum(0, overlap), axis=1)
            union = size.prod(axis=1) + lead[2] * lead[3] - inter
            nearby = inter > 0.3 * union
            nearby[0] = True
            group = order[nearby]
            row = np.average(rows[group], axis=0, weights=scores[ids[group]])
            order = order[~nearby]
            direction = row[8:10] - row[4:6]
            length = np.linalg.norm(direction)
            side = max(row[2:4]) / ratio
            if length < 0.1 or side < 12:
                continue
            up = direction / length
            center = (row[:2] - pad) / ratio + up * side * 0.5
            yield center, up, side * 2.8

    def hand(self, rgb, center, up, span):
        # A canonical crop with wrist at the bottom, rotated back after inference.
        axes = np.float32([[-up[1], up[0]], -up]) * (span / 224)
        matrix = np.column_stack((axes.T, center - 112 * axes.sum(axis=0)))
        sample = cv2.warpAffine(
            rgb, matrix, (224, 224), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR
        )
        xyz, present = self.infer(self.landmarks, sample, ["Identity", "Identity_1"])
        if present.item() < 0.4:
            return None
        return (xyz.reshape(21, 3)[:, :2] - 112) @ axes + center

    def predicted_regions(self, gray):
        # Reuse the last known palm boxes for a few frames. Sparse optical
        # flow estimates translation only. The landmark network still runs on
        # every hand, so a change of pinch is measured on the current frame.
        if not self.cached or self.gray is None or self.gray.shape != gray.shape:
            return []
        points = np.vstack(
            [pts[[0, 5, 9, 13, 17, 6, 10, 14, 18]] for _, pts in self.cached]
        ).astype(np.float32)
        new, good, err = cv2.calcOpticalFlowPyrLK(
            self.gray, gray, points, None, winSize=(23, 23), maxLevel=2
        )
        if new is None:
            return []
        regions = []
        for i, ((center, up, span), _) in enumerate(self.cached):
            idx = slice(i * 9, i * 9 + 9)
            ok = (good[idx].ravel() != 0) & (err[idx].ravel() < 35)
            if ok.sum() < 4:
                return []
            delta = np.median((new[idx] - points[idx])[ok], axis=0)
            if not np.all(np.isfinite(delta)) or np.linalg.norm(delta) > span * 0.62:
                return []
            regions.append((center + delta, up, span))
        return regions

    def scan(self, rgb, regions):
        found = []
        for region in regions:
            pts = self.hand(rgb, *region)
            if pts is None:
                continue
            # A duplicated palm must not count as a second hand.
            if any(
                np.linalg.norm(ps[9] - pts[9]) < 0.12 * region[2] for _, ps in found
            ):
                continue
            found.append((region, pts))
            if len(found) == 2:
                break
        return found

    def __call__(self, rgb):
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        # When only one hand is visible, check for a second hand more often.
        horizon = 4 if len(self.cached) == 2 else 1
        regions = self.predicted_regions(gray) if self.age < horizon else []
        found = self.scan(rgb, regions) if regions else []
        if not regions or len(found) != len(regions):
            found = self.scan(rgb, self.regions(rgb))
            self.age = 0
        else:
            self.age += 1
        self.cached = found
        self.gray = gray
        h, w = rgb.shape[:2]
        return [
            tuple(complex(x * W / w, y * H / h) for x, y in pts) for _, pts in found
        ]

    def close(self):
        pass
