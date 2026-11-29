# Bildanalyse für Scourge-Masken (läuft mit der eigenen Python-Umgebung mit opencv, siehe whisper_job.py).
#   track_job.py track <video> <start> <ende> <x> <y> <w> <h> <aus.json>  – Bereich (Pixel der Quelle) verfolgen (CSRT)
#   track_job.py faces <video> <start> <ende> <modell.onnx> <aus.json>     – Gesichter finden und zu Spuren verbinden
#   track_job.py focus <video> <start> <ende> <modell.onnx> <aus.json>     – wohin schauen? (Gesicht, sonst Bewegung)
# Ausgabe: Fortschritt „P <anteil>“, Ergebnis-JSON mit Boxen [t, x, y, w, h] in Quell-Pixeln (t = Quellzeit, 10/s).
# Bilder kommen per ffmpeg (verkleinert auf 640 px Breite) – gleiche Dekodierung wie im Export, Drehung inklusive.
import json
import subprocess
import sys

import cv2
import numpy as np

STEP = 0.1
SCALE_W = 640


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(out[0]), int(out[1])
    rot = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream_side_data=rotation", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    if any(abs(int(float(x))) % 180 == 90 for x in rot.replace(",", " ").split() if x.strip("-").replace(".", "").isdigit()):
        w, h = h, w
    return w, h


def frames(path, a, b, w, h):
    """Bilder von a bis b (10/s), verkleinert: (Quellzeit, BGR-Bild, Faktor)."""
    sw = min(SCALE_W, w)
    sh = int(round(h * sw / w / 2)) * 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", path, "-vf",
                          f"fps={1 / STEP},scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE)
    n = sw * sh * 3
    k = 0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        yield a + k * STEP, np.frombuffer(buf, np.uint8).reshape(sh, sw, 3), w / sw
        k += 1
    p.wait()


def track(path, a, b, box, out):
    w, h = probe(path)
    total = max(1, int((b - a) / STEP))
    res, tr = [], None
    for k, (t, img, f) in enumerate(frames(path, a, b, w, h)):
        if tr is None:
            tr = cv2.TrackerCSRT.create() if hasattr(cv2, "TrackerCSRT") else cv2.TrackerCSRT_create()
            tr.init(img, tuple(int(v / f) for v in box))
            x, y, bw, bh = box
        else:
            ok, bb = tr.update(img)
            if ok:
                x, y, bw, bh = (v * f for v in bb)
        res.append([round(t, 3), round(x, 1), round(y, 1), round(bw, 1), round(bh, 1)])
        if k % 5 == 0:
            print(f"P {min(1.0, k / total):.3f}", flush=True)
    json.dump({"size": [w, h], "boxes": res}, open(out, "w"))


def faces(path, a, b, model, out):
    w, h = probe(path)
    total = max(1, int((b - a) / STEP))
    det = None
    tracks = []                                   # [{"boxes": [[t,x,y,w,h]], "last": t}]
    for k, (t, img, f) in enumerate(frames(path, a, b, w, h)):
        if det is None:
            det = cv2.FaceDetectorYN.create(model, "", (img.shape[1], img.shape[0]), 0.75, 0.3, 5000)
        _, found = det.detect(img)
        for d in (found if found is not None else []):
            x, y, bw, bh = (float(v) * f for v in d[:4])
            best, score = None, 0.0
            for tk in tracks:                     # an die Spur hängen, deren letzte Box sich am meisten überlappt
                if t - tk["last"] > 1.0:
                    continue
                lx, ly, lw, lh = tk["boxes"][-1][1:]
                ix = max(0, min(x + bw, lx + lw) - max(x, lx))
                iy = max(0, min(y + bh, ly + lh) - max(y, ly))
                iou = ix * iy / (bw * bh + lw * lh - ix * iy + 1e-6)
                if iou > score:
                    best, score = tk, iou
            if best is None or score < 0.2:
                best = {"boxes": [], "last": t}
                tracks.append(best)
            best["boxes"].append([round(t, 3), round(x, 1), round(y, 1), round(bw, 1), round(bh, 1)])
            best["last"] = t
        if k % 5 == 0:
            print(f"P {min(1.0, k / total):.3f}", flush=True)
    tracks = [tk["boxes"] for tk in tracks if len(tk["boxes"]) >= 3]   # Einzeltreffer sind meist Fehlalarme
    json.dump({"size": [w, h], "tracks": tracks}, open(out, "w"))


def focus(path, a, b, model, out):
    """Waagrechter Blickpunkt u (0…1) je 0,1 s: Mitte des größten Gesichts, sonst Schwerpunkt der Bewegung, sonst
    der letzte Wert (Anfang: Mitte). Für Auto-Hochkant."""
    w, h = probe(path)
    total = max(1, int((b - a) / STEP))
    det, prev, u, res = None, None, 0.5, []
    for k, (t, img, f) in enumerate(frames(path, a, b, w, h)):
        if det is None:
            det = cv2.FaceDetectorYN.create(model, "", (img.shape[1], img.shape[0]), 0.7, 0.3, 5000)
        _, found = det.detect(img)
        gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (9, 9), 0)
        src = "mitte"
        if found is not None and len(found):
            big = max(found, key=lambda d: d[2] * d[3])
            u, src = (float(big[0]) + float(big[2]) / 2) / img.shape[1], "gesicht"
        elif prev is not None:
            diff = cv2.threshold(cv2.absdiff(gray, prev), 18, 255, cv2.THRESH_BINARY)[1]
            mo = cv2.moments(diff, binaryImage=True)
            if mo["m00"] > img.shape[0] * img.shape[1] * 0.004:
                u, src = mo["m10"] / mo["m00"] / img.shape[1], "bewegung"
        prev = gray
        res.append([round(t, 3), round(u, 4), src])
        if k % 5 == 0:
            print(f"P {min(1.0, k / total):.3f}", flush=True)
    json.dump({"size": [w, h], "focus": res}, open(out, "w"))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "track":
        _, _, path, a, b, x, y, bw, bh, out = sys.argv
        track(path, float(a), float(b), [float(x), float(y), float(bw), float(bh)], out)
    else:
        _, _, path, a, b, model, out = sys.argv
        (faces if mode == "faces" else focus)(path, float(a), float(b), model, out)
    print("FERTIG", flush=True)
