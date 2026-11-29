# Video-Schnitt für Scourge: eine leichte Mehrspur-Zeitleiste im Stil von DaVinci Resolve.
# Clips (Videos und Musik) liegen als Stücke auf Spuren; mit dem Verschieben-Werkzeug zieht man sie (magnetisch
# an Kanten und Abspielkopf, wählbar), über- und untereinander (Musik unter Gameplay), mit dem Schneiden-Werkzeug
# teilt man per Klick. Die Vorschau läuft über eine Zeituhr: alle Stücke unter dem Abspielkopf spielen zugleich.
# Export über ffmpeg (Bild: oberste Spur gewinnt, Ton: alle Spuren gemischt). Zwischenstände werden gespeichert.
import atexit, hashlib, io, json, math, os, shutil, subprocess, threading, time, weakref

import cairo
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gsk", "4.0")
from gi.repository import Gdk, Gio, GLib, Graphene, Gsk, Gtk

import chrome as ch
import cutedit
import grade
import player

CUTTER_CSS = """
.timeline-frame { background-color: alpha(black, 0.25); border-radius: 12px; }
.seg-row { border-radius: 9px; padding: 3px 6px; }
.seg-row.selected { background-color: alpha(@color9, 0.16); }
.big-time { font-size: 15px; font-weight: 800; font-feature-settings: "tnum"; }
.tl-handle { min-height: 12px; }
.tl-handle > separator { min-height: 3px; min-width: 60px; border-radius: 2px; background-color: alpha(@foreground, 0.3); }
.tl-handle:hover > separator { background-color: @color9; }
.audio-hint { font-size: 18px; font-weight: 800; color: alpha(@foreground, 0.7); }
progressbar.pb trough { min-height: 6px; border-radius: 4px; background-color: alpha(@foreground, 0.15); }
progressbar.pb progress { min-height: 6px; border-radius: 4px; background-color: @color9; }
.cut-canvas { background-color: black; border-radius: 12px; }
.cut-badge { background-color: alpha(black, 0.6); color: white; border-radius: 8px; padding: 4px 10px; font-size: 11px; }
button.cut-tile { background: alpha(@foreground, 0.04); background-image: none; box-shadow: none; text-shadow: none;
    border: 1px solid alpha(@primary, 0.22); border-radius: 10px; padding: 8px 4px 6px; color: @foreground;
    transition: border-color 120ms, background-color 120ms; }
button.cut-tile:hover { border-color: @primary; background-color: alpha(@primary, 0.10); }
button.cut-tile:checked { border-color: @primary; background-color: alpha(@primary, 0.24); }
button.cut-tile:disabled { opacity: 0.4; }
button.cut-tile.big { padding: 18px 14px 14px; min-width: 120px; }
button.cut-tile.big .tile-icon { font-size: 30px; }
.tile-icon { min-height: 30px; font-size: 20px; color: @primary; font-weight: bold; }
.tile-name { font-size: 11px; font-weight: bold; }
.tile-sub { font-size: 10px; color: @secondary; font-weight: normal; }
.ar-glyph { border: 2px solid @primary; border-radius: 3px; }
button.cut-tile:checked .ar-glyph { background-color: alpha(@primary, 0.35); }
.cut-empty { background-color: alpha(@background, 0.82); border-radius: 16px; padding: 26px 30px; }
.cut-empty-title { font-size: 22px; font-weight: 800; }
.cut-bar { padding: 4px 0; }
button.cut-icon, togglebutton.cut-icon { font-size: 16px; padding: 2px 10px; }
button.cut-play { font-size: 20px; padding: 2px 16px; border-radius: 16px; }
button.cut-tile.unused { opacity: 0.55; border-style: dashed; }
button.cut-tile.used { border-color: alpha(@primary, 0.7); }
.cut-used { background-color: @primary; color: @on_primary; border-radius: 8px; padding: 2px 7px; font-size: 10px; font-weight: 800; }
.cut-unused { background-color: alpha(black, 0.65); color: white; border-radius: 8px; padding: 2px 7px; font-size: 10px; font-weight: 800; }
.cut-new { background-color: @color9; color: black; border-radius: 8px; padding: 2px 7px; font-size: 10px; font-weight: 900; }
.exp-info { font-size: 12px; font-weight: 700; font-feature-settings: "tnum"; }
button.exp-badge { font-size: 12px; font-weight: 800; padding: 2px 10px; border-radius: 12px; background-color: alpha(@primary, 0.25); }
.hist-row { padding: 2px 8px; border-radius: 7px; font-size: 12px; }
.hist-row.now { background-color: alpha(@primary, 0.25); font-weight: 800; }
.hist-row.undone { opacity: 0.45; }
.q-row { padding: 6px 2px; border-bottom: 1px solid alpha(@foreground, 0.08); }
.q-name { font-weight: 800; font-size: 12px; }
.q-state { font-size: 11px; font-feature-settings: "tnum"; color: alpha(@foreground, 0.75); }
.q-state.fail { color: @error; }
.fs-win { background-color: black; }
.fs-hint { background-color: alpha(black, 0.6); color: white; border-radius: 10px; padding: 6px 14px; font-size: 12px; }
button.kf-btn { min-width: 26px; padding: 0 4px; }
button.kf-btn.kf-on { color: #ffcc33; font-weight: 900; }
button.seg { padding-left: 2px; padding-right: 2px; font-size: 12px; }
.ton-row { padding: 4px 6px; border-radius: 8px; }
.ton-row:hover { background-color: alpha(@primary, 0.12); }
.ctx-row { padding: 2px 8px; min-height: 24px; border-radius: 7px; font-size: 12px; font-weight: 500; }
.ctx-row:hover { background-color: alpha(@primary, 0.2); }
.ctx-key { font-size: 10px; color: alpha(@foreground, 0.5); }
.ctx-vol { padding: 0 8px; }
.edge-pop { min-width: 300px; }
.keys-title { font-weight: 800; margin-top: 6px; }
.key-cap { font-family: monospace; font-weight: 700; background-color: alpha(@foreground, 0.08); border-radius: 5px; padding: 1px 6px; }
button.cut-go { font-size: 14px; padding: 8px; border-radius: 8px; background-color: @primary; color: @on_primary; }
"""
RULER = 22
GAP = 3                    # Abstand zwischen Spuren
HEAD_W = 96                # Spurkopf: Name + drei Schalter
LANE_H = 46                # Spurhöhe bei 100 % – fest, mehr Spuren werden gescrollt statt gestaucht
MAX_LANES = 20             # Bild- und Tonspuren zusammen
SPARE = 22                 # Platz unter der letzten Spur: dorthin gezogen entsteht eine neue
NEW_LANE_PX = 8            # so weit über den Rand hinaus gezogen entsteht eine neue Spur
EDGE_SCROLL = 24           # so nah am Rand scrollt die Zeitleiste beim Ziehen mit
EDGE = 7                   # so nah (px) an einer Kante = Kante greifen
SNAP_PX = 9                # magnetisch ab so vielen Pixeln
MIN_LEN = 0.1
MAX_ZOOM = 128.0           # Zeitleiste bis auf Einzelbild-Ebene zoomen
DRAFTS = os.path.expanduser("~/.config/scourge/schnitt")
YT_DIR = os.path.expanduser("~/Videos/YouTube")
HANDY_DIR = os.path.expanduser("~/Videos/Handy")
HANDY_CACHE = os.path.expanduser("~/.cache/scourge/handy")
HANDY_NEW_DAYS = 14        # „neu“ = noch nie in ein Projekt geholt und jünger als das
SHUTTLE = (1, 2, 4, 8)     # J/K/L: jedes weitere Drücken schneller
KEYS = (("Abspielen", (("Leertaste", "Abspielen / Pause"), ("J  K  L", "Rückwärts · Stopp · Vorwärts (mehrfach = 2×, 4×, 8×)"),
                       ("K + J / L", "K halten: ein Bild zurück / vor"), ("← →", "Ein Bild (mit Umschalt 1 s)"),
                       ("Pos1  Ende", "Anfang / Ende"), ("↑ ↓", "Zum vorigen / nächsten Schnitt oder Marker"),
                       ("B", "Marker setzen / entfernen"), ("Marker anklicken", "Markieren – ziehen verschiebt, Entf löscht"))),
        ("Werkzeuge", (("V", "Verschieben"), ("C", "Schneiden (Klick teilt)"), ("N", "Magnetisch an/aus"),
                       ("G", "Raster in der Vorschau an/aus"), ("Strg+L", "Schleife an/aus"))),
        ("Stück", (("S", "Am Abspielkopf teilen"), ("I  O", "Anfang / Ende hier"),
                   ("Entf", "Löschen – die Lücke bleibt"),
                   ("Umschalt+Entf", "Entfernen – Folgendes rückt nach (ohne Auswahl: Lücke schließen)"),
                   ("Umschalt+Klick", "Mehrere Stücke markieren"), ("Strg+G", "Gruppieren (Umschalt: lösen)"),
                   ("Strg+← →", "Zum vorigen / nächsten Keyframe"),
                   ("T", "Übergang „Weich“ am nächsten Schnitt"), ("Umschalt+T", "Text einfügen"),
                   ("Alt+← →", "Verschieben um ein Bild (mit Umschalt 1 s)"), ("Alt+↑ ↓", "Auf andere Spur"),
                   (",  .", "Anfang ein Bild früher / später"), ("Umschalt+,  .", "Ende ein Bild früher / später"),
                   ("M", "Stumm"), ("Strg+C X V D", "Kopieren · Ausschneiden · Einfügen · Duplizieren"),
                   ("Rechtsklick", "Alles für dieses Stück, z. B. Ton vom Bild trennen"),
                   ("Klick auf Kante", "Übergang und Ton-Blende wählen"))),
        ("Ansicht & Projekt", (("+  −", "Zoom"), ("Umschalt+Z", "Alles zeigen"), ("F", "Markiertes zeigen"),
                               ("Umschalt+F", "Vollbild-Vorschau (Esc schließt)"),
                               ("1 … 7", "Reiter Medien · Schnitt · Clip · Ton · Look · Format · Export"), ("Strg+I", "Medien hinzufügen"),
                               ("Strg+S", "Projekt speichern (Umschalt: unter neuem Namen)"), ("Strg+O", "Projekt öffnen"),
                               ("W", "Rechte untere Ecke: Werkzeuge / Zeitleiste"), ("Strg +  −  0", "Bedienelemente größer / kleiner / normal"), ("Strg+Umschalt+E", "Exportieren"),
                               ("Strg+Z  Y", "Rückgängig / Wiederholen"), ("?", "Diese Übersicht"))))
# was ein Stück außer Quelle/Zeit/Spur noch haben kann (gespeichert und mitkopiert). ain/aout = Ton-Blende {"d"} (0 = hart),
# axf = Ton-Überblendung vom vorigen Stück, part = "v" nur Bild / "a" nur Ton (getrennt)
ITEM_KEYS = ("vol", "mute", "grp", "tf", "kf", "tin", "tout", "nr", "wind", "cc", "txt", "masks", "ain", "aout", "axf", "part", "alane")
MKEY = ("media", "media2", "media3", "media4")     # Player je Quelle: 0/1 = Bild+Ton, 2/3 = nur Ton (getrennter Ton)
PROXY_DIR = os.path.expanduser("~/.cache/scourge/vorschau")
PROXY_SHORT = 720          # kurze Seite der Vorschau-Kopie
HDR_TRC = ("arib-std-b67", "smpte2084")
# HDR (HLG/PQ) → SDR: linear, Hable-Tonemapping, zurück nach BT.709
TONEMAP = "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"
TO_HLG = "zscale=pin=709:tin=709:min=709:rin=tv:p=2020:t=arib-std-b67:m=2020_ncl:r=tv"   # SDR-Clip in HDR-Projekt
PROJ_DEFAULT = {"aspect": "orig", "res": 1080, "fps": 0, "hdr": False, "fill": True, "preset": None, "interp": False,
                "level": False, "loud": "off", "duck": 0}
# Vorlagen: (Schlüssel, Name, Untertitel, Einstellungen, höchste Länge in s oder None)
PRESETS = (("reel", "Reel", "Instagram · 9:16 · 1080p · 30", dict(aspect="9:16", res=1080, fps=30), 180),
           ("story", "Story", "Instagram · 9:16 · 1080p · 30", dict(aspect="9:16", res=1080, fps=30), 60),
           ("post", "Beitrag", "Instagram · 4:5 · 1080p · 30", dict(aspect="4:5", res=1080, fps=30), 3600),
           ("square", "Quadrat", "1:1 · 1080p · 30", dict(aspect="1:1", res=1080, fps=30), None),
           ("tiktok", "TikTok", "9:16 · 1080p · 30", dict(aspect="9:16", res=1080, fps=30), 600),
           ("shorts", "Shorts", "YouTube · 9:16 · 1080p · 30", dict(aspect="9:16", res=1080, fps=30), 180),
           ("yt", "YouTube", "16:9 · 1080p", dict(aspect="16:9", res=1080, fps=0), None),
           ("yt4k", "YT 4K", "YouTube · 16:9 · 2160p", dict(aspect="16:9", res=2160, fps=0), None))
VAAPI_DEV = "/dev/dri/renderD128"
IMG_DIR = os.path.expanduser("~/.cache/scourge/bilder")   # Bilder/Sticker: gedreht (EXIF) und verkleinert als PNG
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".avif")
IMG_DUR = 3600.0           # ein Bild „dauert“ beliebig lang – das Stück bestimmt die Länge
IMG_LEN = 5.0              # so lang wird ein Bild beim Hinzufügen
TF_DEFAULT = {"x": 0.0, "y": 0.0, "scale": 1.0, "rot": 0.0, "op": 1.0, "flip": False,
              "cl": 0.0, "ct": 0.0, "cr": 0.0, "cb": 0.0, "fit": "proj"}


def tf_of(it):
    return TF_DEFAULT | (it.get("tf") or {})


ANIM = ("x", "y", "scale", "rot", "op")     # Werte, die Keyframes bekommen können


def tf_identity(it):
    if it.get("kf"):
        return False
    t = tf_of(it)
    return all(t[k] == v for k, v in TF_DEFAULT.items())


def kf_value(pts, t):
    """Wert zur Quellzeit t aus Keyframes [[t, v], …] (sortiert): weich ein- und ausgeblendet (smoothstep)."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t < t1:
            u = (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * u * u * (3 - 2 * u)
    return pts[-1][1]


def tf_at(it, T):
    """Transformation zur Projektzeit T (Keyframes eingerechnet)."""
    t = tf_of(it)
    kf = it.get("kf")
    if kf:
        ts = it["s"] + (T - it["pos"])
        t = t | {k: kf_value(v, ts) for k, v in kf.items() if v}
    return t


def kf_expr(pts, it, var="t", mul=1.0):
    """Dasselbe als ffmpeg-Ausdruck über die Ausgabezeit (var); Keyframe-Zeiten sind Quellzeiten."""
    P = [(it["pos"] + t - it["s"], v * mul) for t, v in pts]
    e = f"{P[-1][1]:.5f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(P, P[1:]))):
        u = f"(({var}-{t0:.4f})/{max(1e-4, t1 - t0):.4f})"
        e = f"if(lt({var},{t1:.4f}),{v0:.5f}+({v1 - v0:.5f})*{u}*{u}*(3-2*{u}),{e})"
    return f"if(lt({var},{P[0][0]:.4f}),{P[0][1]:.5f},{e})"


def layer_geom(ar, t, W, H, fill):
    """Ebene im Bild W×H: (Mitte x, Mitte y, sichtbare Breite, Höhe, ganze Breite, Höhe, Versatz x, y des Ganzen
    zur sichtbaren Mitte). ar = Seitenverhältnis der Quelle, t = vollständige Transformation (tf_of)."""
    keep_w, keep_h = max(0.05, 1 - t["cl"] - t["cr"]), max(0.05, 1 - t["ct"] - t["cb"])
    var = ar * keep_w / keep_h
    cover = fill if t["fit"] == "proj" else t["fit"] == "fill"
    if (W / H < var) == cover:
        ch, cw = H, H * var
    else:
        cw, ch = W, W / var
    cw, ch = cw * t["scale"], ch * t["scale"]
    fw, fh = cw / keep_w, ch / keep_h
    return W / 2 + t["x"] * W, H / 2 + t["y"] * H, cw, ch, fw, fh, -cw / 2 - t["cl"] * fw, -ch / 2 - t["ct"] * fh


def layer_filter(c, it, W, H, fill, conv, hdr):
    """ffmpeg-Kette für eine verschobene/skalierte/gedrehte Ebene (mit Alpha), passend zu layer_geom."""
    if it.get("kf"):
        return layer_filter_anim(c, it, W, H, fill, conv, hdr)
    t = tf_of(it)
    ar = (c["w"] / c["h"]) if c.get("w") and c.get("h") else 16 / 9
    _cx, _cy, cw, ch, fw, fh, _ox, _oy = layer_geom(ar, t, W, H, fill)

    def ev(x):
        return max(2, min(16000, int(round(x / 2)) * 2))
    FW, FH = ev(fw), ev(fh)
    f = [f"scale={FW}:{FH}"]
    if t["cl"] or t["ct"] or t["cr"] or t["cb"]:
        f.append(f"crop={min(FW, ev(cw))}:{min(FH, ev(ch))}:{int(t['cl'] * FW)}:{int(t['ct'] * FH)}")
    if t["flip"]:
        f.append("hflip")
    if conv:
        f.append(conv.lstrip(","))
    f.append("format=" + ("yuva420p10le" if hdr else "yuva420p"))
    if t["rot"]:
        a = f"{t['rot']:.3f}*PI/180"
        f.append(f"rotate={a}:ow=rotw({a}):oh=roth({a}):c=none")
    if t["op"] < 0.999:
        f.append(f"lutyuv=a='val*{max(0.0, t['op']):.3f}'")
    f.append("setsar=1")
    return ",".join(f), f"(main_w-overlay_w)/2+{t['x'] * W:.2f}", f"(main_h-overlay_h)/2+{t['y'] * H:.2f}"


def layer_filter_anim(c, it, W, H, fill, conv, hdr):
    """Wie layer_filter, aber Größe/Drehung/Deckkraft/Position folgen den Keyframes: Zuschnitt zuerst (fest), dann
    Größe je Bild (scale eval=frame), auf feste Größe auffüllen (pad), drehen, Deckkraft (geq), Lage im overlay."""
    t = tf_of(it)
    kf = {k: v for k, v in (it.get("kf") or {}).items() if v}
    ar = (c["w"] / c["h"]) if c.get("w") and c.get("h") else 16 / 9
    _cx, _cy, cw1, ch1, *_ = layer_geom(ar, t | {"scale": 1.0}, W, H, fill)
    sc = kf_expr(kf["scale"], it) if "scale" in kf else f"{t['scale']:.5f}"
    smax = max([v for _, v in kf.get("scale", [])] + [t["scale"]])
    PW, PH = int(cw1 * smax / 2 + 2) * 2, int(ch1 * smax / 2 + 2) * 2
    f = []
    if conv:
        f.append(conv.lstrip(","))
    keep_w, keep_h = max(0.05, 1 - t["cl"] - t["cr"]), max(0.05, 1 - t["ct"] - t["cb"])
    if t["cl"] or t["ct"] or t["cr"] or t["cb"]:
        f.append(f"crop=iw*{keep_w:.5f}:ih*{keep_h:.5f}:iw*{t['cl']:.5f}:ih*{t['ct']:.5f}")
    if t["flip"]:
        f.append("hflip")
    f.append(f"scale=w='max(2,trunc({cw1:.3f}*{sc}/2)*2)':h='max(2,trunc({ch1:.3f}*{sc}/2)*2)':eval=frame")
    f.append("format=" + ("yuva420p10le" if hdr else "yuva420p"))
    f.append(f"pad=w={PW}:h={PH}:x='(ow-iw)/2':y='(oh-ih)/2':color=black@0:eval=frame")
    if "rot" in kf or t["rot"]:
        a = kf_expr(kf["rot"], it) if "rot" in kf else f"{t['rot']:.3f}"
        f.append(f"rotate=a='({a})*PI/180':ow='hypot(iw,ih)':oh='hypot(iw,ih)':c=none")
    if "op" in kf:
        f.append(f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)*max(0,min(1,{kf_expr(kf['op'], it, 'T')}))'")
    elif t["op"] < 0.999:
        f.append(f"lutyuv=a='val*{max(0.0, t['op']):.3f}'")
    f.append("setsar=1")
    x = kf_expr(kf["x"], it, mul=W) if "x" in kf else f"{t['x'] * W:.2f}"
    y = kf_expr(kf["y"], it, mul=H) if "y" in kf else f"{t['y'] * H:.2f}"
    return ",".join(f), f"'(main_w-overlay_w)/2+{x}'", f"'(main_h-overlay_h)/2+{y}'"


TEMPO_DIR = os.path.expanduser("~/.cache/scourge/tempo")
MCI = "mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"      # beste Zwischenbilder von ffmpeg (langsam, ein Kern)
RAMPS = {   # Tempo über die Abspiel-Reihenfolge u ∈ [0, 1]
    "slowdown": ("Schnell → Zeitlupe", lambda u: 3.0 + (0.35 - 3.0) * u * u * (3 - 2 * u)),
    "midslow": ("Zeitlupe Mitte", lambda u: 1.0 - 0.7 * math.sin(math.pi * u) ** 2),
    "midfast": ("Schnell Mitte", lambda u: 1.0 + 3.0 * math.sin(math.pi * u) ** 2),
}
_TEMPO_LOCK = threading.Lock()


def atempo(v):
    """atempo kann je Filter nur 0,5–100: kleinere Tempi als Kette."""
    out = []
    while v < 0.5:
        out.append("atempo=0.5")
        v /= 0.5
    return ",".join(out + [f"atempo={v:.5f}"])


def tempo_pieces(s, e, rc):
    """Plan: Abschnitte (a, b) der Quelle mit Tempo v, in Abspiel-Reihenfolge, je höchstens 2 s (parallel rechenbar,
    rückwärts braucht so wenig Speicher). Ergebnis [(a, b, v)] samt Startzeit im neuen Clip."""
    L = e - s
    n = max(16 if rc.get("ramp") else 1, math.ceil(L / 2.0))
    out, o = [], 0.0
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        a, b = (e - u1 * L, e - u0 * L) if rc.get("rev") else (s + u0 * L, s + u1 * L)
        v = RAMPS[rc["ramp"]][1]((u0 + u1) / 2) if rc.get("ramp") else rc.get("speed", 1.0)
        out.append({"a": a, "b": b, "v": v, "o": o})
        o += (b - a) / v
    return out, o


def tempo_map(pieces, rev, t):
    """Quellzeit t → Zeit im neuen Clip (für Keyframes); None, wenn außerhalb."""
    for p in pieces:
        if p["a"] - 1e-6 <= t <= p["b"] + 1e-6:
            return p["o"] + ((p["b"] - t) if rev else (t - p["a"])) / p["v"]
    return None


def tempo_piece_cmd(c, p, rc, F, short, out):
    """ffmpeg für ein Abschnitt: Zwischenbilder (Zeitlupe/Unschärfe), Tempo, rückwärts, Ton passend."""
    v = p["v"]
    vf = ["setpts=PTS-STARTPTS"]
    w, h = c.get("w") or 1920, c.get("h") or 1080
    if min(w, h) > short:                                  # gleich auf Projektgröße: spart viel Rechenzeit
        vf.append(f"scale={-2 if w > h else short}:{short if w > h else -2}")
    if rc.get("rev"):
        vf.append("reverse")
    blur = {0: 0, 1: 0.5, 2: 1.0}[rc.get("blur", 0)]       # Verschlusszeit: 180° bzw. 360°
    sub = 4 if blur and v < 1.5 else 1                      # Unterbilder je Ausgabebild für die Unschärfe
    if blur and v >= 1.5:                                   # schneller: echte Nachbarbilder mischen (billig)
        vf.append(f"tmix=frames={max(2, round(v * blur))}")
    if (rc.get("smooth") and v < 1) or sub > 1:
        vf.append(f"minterpolate=fps={min(480, F * sub / v):.3f}:{MCI}")
    vf.append(f"setpts=PTS/{v:.5f}")
    if sub > 1:
        vf.append(f"tmix=frames={max(2, round(sub * blur))}")
    vf.append(f"fps={F:.3f}")
    ten = c.get("bits", 8) > 8
    vf.append("format=" + ("yuv420p10le" if ten else "yuv420p"))
    cmd = ["ffmpeg", "-v", "error", "-y", "-nostats", "-progress", "pipe:1", "-ss", f"{p['a']:.4f}",
           "-t", f"{p['b'] - p['a']:.4f}", "-i", c["path"], "-vf", ",".join(vf)]
    if c.get("has_audio"):
        af = (["areverse"] if rc.get("rev") else []) + [atempo(v)]
        cmd += ["-af", ",".join(af) + ",aresample=48000", "-c:a", "aac", "-b:a", "192k", "-ac", "2"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-crf", "12", "-preset", "fast", "-g", str(int(F))]
    if c.get("hdr"):
        cmd += ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"]
    return cmd + [out]


def tempo_bake(c, s, e, rc, F, short, progress):
    """Neuen Clip rechnen (Abschnitte parallel, dann ohne Neukodieren aneinander). Liefert (Datei, Abschnitte)."""
    from concurrent.futures import ThreadPoolExecutor
    pieces, total = tempo_pieces(s, e, rc)
    st = os.stat(c["path"])
    key = json.dumps([c["path"], st.st_mtime_ns, round(s, 4), round(e, 4), rc, round(F, 3), short], sort_keys=True)
    out = os.path.join(TEMPO_DIR, hashlib.sha1(key.encode()).hexdigest()[:16] + ".mp4")
    if os.path.exists(out):
        return out, pieces
    work = out + ".teile"
    os.makedirs(work, exist_ok=True)
    done = [0.0] * len(pieces)

    def one(i):
        p = pieces[i]
        f = os.path.join(work, f"{i:04d}.mp4")
        proc = subprocess.Popen(tempo_piece_cmd(c, p, rc, F, short, f), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        for line in proc.stdout:
            if line.startswith("out_time_us="):
                try:
                    done[i] = min((p["b"] - p["a"]) / p["v"], int(line.split("=")[1]) / 1e6)
                except ValueError:
                    pass
                progress(sum(done) / max(total, 1e-6))
        err = proc.stderr.read()
        if proc.wait() != 0:
            raise RuntimeError((err.strip().splitlines() or ["?"])[-1][:120])
        return f

    with _TEMPO_LOCK:
        workers = max(1, min(6, (os.cpu_count() or 2) // 2))   # je ffmpeg ein Kern für die Zwischenbilder
        with ThreadPoolExecutor(workers) as ex:
            files = list(ex.map(one, range(len(pieces))))
        lst = os.path.join(work, "liste.txt")
        with open(lst, "w") as fh:
            fh.writelines(f"file '{f}'\n" for f in files)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                            "-movflags", "+faststart", out + ".part.mp4"], capture_output=True, text=True)
        shutil.rmtree(work, ignore_errors=True)
        if r.returncode != 0:
            raise RuntimeError((r.stderr.strip().splitlines() or ["?"])[-1][:120])
        os.replace(out + ".part.mp4", out)
    return out, pieces


# ---------- Übergänge: jede Kurve EINMAL als Formel – Python wertet sie für die Vorschau aus, ffmpeg im Export.
# P = Fortschritt 0…1 im Übergangsfenster. Schlüssel: a = Deckkraft, z = Zoom, x = Versatz (Bildbreiten),
# b = Unschärfe (Sigma als Anteil der Bildhöhe), bh = Bewegungsunschärfe waagrecht (Anteil der Breite),
# c = Farbschleier (Farbe, Formel) über dem Bild.
_E = "(P*P*(3-2*P))"                                     # weich an- und auslaufen
_BUMP = "(1-abs(2*P-1))"                                 # 0 → 1 (Mitte) → 0
_Q = "IF(lt(P,0.5),4*P*P*P,1-pow(2-2*P,3)/2)"           # schnell in der Mitte (Kameraschwenk)
TRANS = {   # Name, Standarddauer, Wirkung auf das alte Stück (out) und das neue (in)
    "soft": ("Weich", 0.8, {}, {"a": _E}),
    "black": ("Schwarzblende", 1.0, {}, {"a": "gte(P,0.5)", "c": ("black", f"pow({_BUMP},0.6)")}),
    "flash": ("Weißblitz", 0.4, {}, {"a": "gte(P,0.5)", "c": ("white", f"pow({_BUMP},1.5)")}),
    "blur": ("Unschärfe", 0.9, {"b": f"0.05*{_E}"}, {"b": f"0.05*(1-{_E})", "a": _E}),
    "zoom": ("Zoom", 0.6, {"z": "1+1.2*pow(P,2)", "b": "0.035*pow(P,1.5)"},
             {"z": "1+0.8*pow(1-P,2.5)", "b": "0.035*pow(1-P,1.5)", "a": "clip((P-0.4)/0.2,0,1)"}),
    "whip": ("Wischschwenk", 0.5, {"x": f"-{_Q}", "bh": f"0.05*pow({_BUMP},1.5)"},
             {"x": f"1-{_Q}", "bh": f"0.05*pow({_BUMP},1.5)"}),
}
FADES = {   # Ein-/Ausblenden ohne Nachbarn: Wirkung beim Einblenden (P 0→1); Ausblenden = rückwärts
    "black": ("Aus Schwarz", 1.0, {"c": ("black", f"1-{_E}")}),
    "white": ("Aus Weiß", 0.8, {"c": ("white", f"1-{_E}")}),
    "blur": ("Aus Unschärfe", 1.0, {"b": f"0.03*(1-{_E})", "c": ("black", f"0.5*(1-{_E})")}),
    # für Texte und andere Ebenen (y/x = Versatz in Bildhöhen/-breiten, w = aufgedeckter Anteil von links)
    "fade": ("Einblenden", 0.6, {"a": _E}),
    "rise": ("Von unten", 0.7, {"a": _E, "y": f"0.05*(1-{_E})"}),
    "slide": ("Von links", 0.7, {"a": _E, "x": f"-0.06*(1-{_E})"}),
    "reveal": ("Aufdecken", 0.9, {"w": _E}),
}
_NS = {"abs": abs, "pow": pow, "min": min, "max": max, "lt": lambda a, b: float(a < b), "gte": lambda a, b: float(a >= b),
       "clip": lambda v, lo, hi: max(lo, min(hi, v)), "IF": lambda c, a, b: a if c else b}


def fx_value(formula, p):
    return float(eval(formula, {"__builtins__": {}}, _NS | {"P": max(0.0, min(1.0, p))}))


def fx_expr(formula, t0, d, var="t"):
    """Formel als ffmpeg-Ausdruck über die Zeit var im Fenster [t0, t0+d]."""
    return formula.replace("IF(", "if(").replace("P", f"clip(({var}-{t0:.4f})/{max(d, 1e-3):.4f},0,1)")


FADE_OF = {"soft": "black", "black": "black", "flash": "white", "white": "white", "blur": "blur", "zoom": "blur",
           "whip": "blur", "fade": "fade", "rise": "rise", "slide": "slide", "reveal": "reveal"}   # ohne Nachbarn → Blende


def item_fx(it, links, length, full=True):
    """Wirkungen eines Stücks: [(Fenster-Start, Dauer, Formeln, rückwärts, Rolle)] – Übergänge mit Nachbarn
    (in/out) und Blenden am Anfang/Ende (fin/fout). Ebenen (nicht Vollbild): Farbschleier wird Durchsichtigkeit."""
    out = []
    ln = length(it)
    lk = links.get(it["id"], {})
    if lk.get("in"):
        _a, d, typ = lk["in"]
        out.append((it["pos"] - d / 2, d, TRANS[typ][3], False, "in"))
    elif (it.get("tin") or {}).get("type") in FADE_OF:
        f = it["tin"]
        out.append((it["pos"], min(f["d"], ln), FADES[FADE_OF[f["type"]]][2], False, "fin"))
    if lk.get("out"):
        _b, d, typ = lk["out"]
        out.append((it["pos"] + ln - d / 2, d, TRANS[typ][2], False, "out"))
    elif (it.get("tout") or {}).get("type") in FADE_OF:
        f = it["tout"]
        d = min(f["d"], ln)
        out.append((it["pos"] + ln - d, d, FADES[FADE_OF[f["type"]]][2], True, "fout"))   # rückwärts: Ausblenden
    if not full:
        out = [(t0, d, ({k: v for k, v in form.items() if k == "b"} | {"a": f"(1-({form['c'][1]}))"} if "c" in form else
                        {k: v for k, v in form.items() if k in ("a", "b", "x", "y", "w")}), rev, role)
               for t0, d, form, rev, role in out]
    return out


def audio_fx(it, links, alinks, ln):
    """Ton eines Stücks: (Verlängerung vorn, hinten, Fenster für fx_gain). Eigene Ton-Blenden gehen vor, sonst folgt
    der Ton dem Bild-Übergang. Vorschau und Export rechnen damit."""
    lk, al = links.get(it["id"], {}), alinks.get(it["id"], {})
    p, e = it["pos"], it["pos"] + ln
    pre = post = 0.0
    win = []
    own = it.get("ain") or it.get("axf")
    if al.get("in"):
        d = al["in"]
        pre = d / 2
        win.append((p - pre, d, {}, False, "in"))
    elif own:
        win.append((p, min(own["d"], ln), {}, False, "fin"))
    elif lk.get("in"):
        d = lk["in"][1]
        pre = d / 2
        win.append((p - pre, d, {}, False, "in"))
    elif (it.get("tin") or {}).get("type") in FADE_OF:
        win.append((p, min(it["tin"]["d"], ln), {}, False, "fin"))
    if al.get("out"):
        d = al["out"]
        post = d / 2
        win.append((e - post, d, {}, False, "out"))
    elif it.get("aout"):
        d = min(it["aout"]["d"], ln)
        win.append((e - d, d, {}, False, "fout"))
    elif lk.get("out"):
        d = lk["out"][1]
        post = d / 2
        win.append((e - post, d, {}, False, "out"))
    elif (it.get("tout") or {}).get("type") in FADE_OF:
        d = min(it["tout"]["d"], ln)
        win.append((e - d, d, {}, False, "fout"))
    return pre, post, [w for w in win if w[1] > 1e-3]


def fx_gain(fxs, T):
    """Lautstärke im Übergang: gleiche Leistung (Sinus/Kosinus) – wie afade curve=qsin im Export."""
    g = 1.0
    for t0, d, _form, _rev, role in fxs:
        if t0 - 1e-6 <= T <= t0 + d + 1e-6:
            p = max(0.0, min(1.0, (T - t0) / max(d, 1e-3)))
            g *= math.cos(p * math.pi / 2) if role in ("out", "fout") else math.sin(p * math.pi / 2)
    return g


def fx_at(fxs, T):
    """Wirkung zur Zeit T (Vorschau): Werte aller Fenster, in denen T liegt."""
    r = {}
    for t0, d, form, rev, _role in fxs:
        if t0 - 1e-6 <= T <= t0 + d + 1e-6:
            p = (T - t0) / max(d, 1e-3)
            p = 1 - p if rev else p
            for k, f in form.items():
                if k == "c":
                    r["c"] = (f[0], fx_value(f[1], p))
                else:
                    v = fx_value(f, p)
                    r[k] = r.get(k, 1.0 if k in ("a", "z") else 0.0) * v if k in ("a", "z") else r.get(k, 0.0) + v
    return r


def fx_ffmpeg(fxs, key, default, var="t"):
    """Stückweiser ffmpeg-Ausdruck für einen Wert (außerhalb der Fenster: default)."""
    e = f"{default}"
    for t0, d, form, rev, _role in fxs:
        if key in form:
            f = form[key][1] if key == "c" else form[key]
            if rev:
                f = f.replace("P", "(1-P)")
            e = f"if(between({var},{t0:.4f},{t0 + d:.4f}),{fx_expr(f, t0, d, var)},{e})"
    return e


def fx_windows(fxs, keys):
    """enable-Ausdruck: nur in Fenstern rechnen, die einen der Werte ändern."""
    w = [f"between(t,{t0:.4f},{t0 + d:.4f})" for t0, d, form, _r, _ro in fxs if any(k in form for k in keys)]
    return "+".join(w)


TON_DIR = os.path.expanduser("~/.cache/scourge/ton")
LEVEL_REF = -18.0          # „gleich laut“: jedes Stück auf diese Lautheit (LUFS), danach die Norm fürs Ziel
LOUD = {"off": ("Aus", None), "social": ("Social −14", -14.0), "calm": ("Ruhig −16", -16.0), "film": ("Film −23", -23.0)}
DUCK = {0: ("Aus", None, 1.0), 1: ("Leicht", 5, 0.45), 2: ("Stark", 12, 0.2)}   # Name, ffmpeg-ratio, Vorschau-Faktor
NR = {0: "", 1: "afftdn=nr=12:nf=-50", 2: "afftdn=nr=24:nf=-40:tn=1"}
WIND = "highpass=f=100,bandreject=f=50:width_type=h:w=6,bandreject=f=100:width_type=h:w=6"
MUSICALIST_OFF = os.path.expanduser("~/.local/share/musicalist/offline")
MUSICALIST_HIST = os.path.expanduser("~/.local/share/rice-apps/music/history.json")


def ton_cache(path):
    st = os.stat(path)
    return os.path.join(TON_DIR, hashlib.md5(f"{path}:{st.st_mtime_ns}".encode()).hexdigest() + ".json")


def analyse_audio(path):
    """Lautheit (integriert, LUFS) und Verlauf (momentan, alle 0,1 s) – für „gleich laut“ und Ducking."""
    f = ton_cache(path)
    try:
        return json.load(open(f))
    except (OSError, ValueError):
        pass
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
                        "ebur128=metadata=1,ametadata=print:key=lavfi.r128.M:file=-", "-f", "null", "-"],
                       capture_output=True, text=True)
    env = [max(-70.0, float(l.split("=")[1])) for l in r.stdout.splitlines() if l.startswith("lavfi.r128.M=")]
    I = next((float(l.split()[1]) for l in r.stderr.splitlines() if l.strip().startswith("I:") and "LUFS" in l), None)
    out = {"I": I if I is not None and I > -69 else None, "M": [round(v, 1) for v in env]}
    os.makedirs(TON_DIR, exist_ok=True)
    json.dump(out, open(f, "w"))
    return out


def find_beats(path):
    """Beats (Sekunden) mit aubio; zwischengespeichert."""
    f = ton_cache(path)
    data = {}
    try:
        data = json.load(open(f))
        if "beats" in data:
            return data["beats"]
    except (OSError, ValueError):
        pass
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "44100", wav], check=True)
        out = subprocess.run(["aubiotrack", "-i", wav], capture_output=True, text=True).stdout
    beats = [round(float(x), 3) for x in out.split() if x.replace(".", "", 1).isdigit()]
    data["beats"] = beats
    os.makedirs(TON_DIR, exist_ok=True)
    json.dump(data, open(f, "w"))
    return beats


def level_gain(c):
    """dB, um ein Stück auf LEVEL_REF zu bringen (begrenzt, Stille bleibt Stille)."""
    I = (c.get("ton") or {}).get("I")
    return 0.0 if I is None else max(-15.0, min(15.0, LEVEL_REF - I))


# ---------- Texte & Titel: Pango/Cairo rendert den Text als durchsichtiges Bild in Projektgröße. Vorschau und Export
# nutzen dieselbe Datei → pixelgleich. Lage/Größe/Keyframes kommen von der Ebene (tf/kf), Animationen von FADES.
TEXT_DIR = os.path.expanduser("~/.cache/scourge/texte")
TEXT_FONTS = ("Adwaita Sans", "Anton", "Noto Serif Display", "Noto Sans", "DejaVu Serif")
TEXT_STYLES = {   # Name → Vorgaben (Größe = Anteil der kurzen Bildseite, Abstand = Anteil der Schriftgröße)
    "Titel": {"font": "Adwaita Sans", "weight": 800, "size": 0.09, "spacing": -0.01, "shadow": 0.6},
    "Kino": {"font": "Noto Serif Display", "weight": 300, "size": 0.065, "spacing": 0.3, "upper": True, "shadow": 0.35},
    "Plakativ": {"font": "Anton", "weight": 400, "size": 0.12, "upper": True, "shadow": 0.8},
    "Untertitel": {"font": "Adwaita Sans", "weight": 600, "size": 0.045, "box": True, "box_alpha": 0.55},
    "Minimal": {"font": "Adwaita Sans", "weight": 300, "size": 0.035, "spacing": 0.25, "upper": True},
    "Zitat": {"font": "Noto Serif Display", "weight": 400, "italic": True, "size": 0.06, "color": "#fff3e0", "shadow": 0.4},
    "Neon": {"font": "Adwaita Sans", "weight": 700, "size": 0.08, "color": "#7ef9ff", "glow": True},
    "Etikett": {"font": "Adwaita Sans", "weight": 700, "size": 0.04, "color": "#111111", "box": True, "box_color": "#ffffff",
                "box_alpha": 0.95},
}
TEXT_DEFAULT = {"text": "Titel", "style": "Titel", "font": "Adwaita Sans", "weight": 700, "size": 0.08, "spacing": 0.0,
                "upper": False, "italic": False, "color": "#ffffff", "shadow": 0.0, "glow": False, "box": False,
                "box_color": "#000000", "box_alpha": 0.55}


def text_spec(t):
    return TEXT_DEFAULT | (t or {})


def render_text(spec, W, H):
    """Text → PNG (W×H, durchsichtig, Text in der Mitte). Liefert (Pfad, (x0, x1) Anteil der Breite, die der Text belegt)."""
    import numpy as np
    from PIL import Image, ImageFilter
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
    sp = text_spec(spec)
    if sp.get("shape"):
        return cutedit.render_shape(spec, W, H)
    key = hashlib.md5(json.dumps([sp, W, H], sort_keys=True).encode()).hexdigest()[:16]
    out = os.path.join(TEXT_DIR, key + ".png")
    meta = out + ".json"
    if os.path.exists(out) and os.path.exists(meta):
        return out, tuple(json.load(open(meta)))
    px = max(6.0, sp["size"] * min(W, H))                # kurze Seite: quer und hochkant gleich groß
    txt = sp["text"].upper() if sp["upper"] else sp["text"]

    def layout_on(cr):
        lay = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription.from_string(sp["font"])
        fd.set_absolute_size(px * Pango.SCALE)
        fd.set_weight(int(sp["weight"]))
        if sp["italic"]:
            fd.set_style(Pango.Style.ITALIC)
        lay.set_font_description(fd)
        lay.set_alignment(Pango.Alignment.CENTER)
        lay.set_width(int(W * 0.9 * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        attrs = Pango.AttrList()
        if sp["spacing"]:
            attrs.insert(Pango.attr_letter_spacing_new(int(sp["spacing"] * px * Pango.SCALE)))
        lay.set_attributes(attrs)
        lay.set_text(txt or " ", -1)
        return lay

    def surf_to_img(surf):
        surf.flush()
        return Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRa", surf.get_stride(), 1)

    def hexrgb(h):
        h = h.lstrip("#")
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    # Text selbst
    s_txt = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(s_txt)
    lay = layout_on(cr)
    ink, logical = lay.get_pixel_extents()
    lw, lh = logical.width, logical.height
    x0, y0 = (W - lay.get_width() / Pango.SCALE) / 2, (H - lh) / 2
    cr.move_to(x0, y0)
    cr.set_source_rgb(*hexrgb(sp["color"]))
    PangoCairo.show_layout(cr, lay)
    text_img = surf_to_img(s_txt)
    tx0, tx1 = x0 + ink.x, x0 + ink.x + ink.width
    ty0, ty1 = y0 + ink.y, y0 + ink.y + ink.height
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if sp["box"]:                                         # Kasten mit runden Ecken hinter dem Text
        pad = px * 0.35
        s_box = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        cb = cairo.Context(s_box)
        r = px * 0.22
        bx0, by0, bx1, by1 = tx0 - pad, ty0 - pad * 0.8, tx1 + pad, ty1 + pad * 0.8
        cb.new_sub_path()
        cb.arc(bx1 - r, by0 + r, r, -math.pi / 2, 0); cb.arc(bx1 - r, by1 - r, r, 0, math.pi / 2)
        cb.arc(bx0 + r, by1 - r, r, math.pi / 2, math.pi); cb.arc(bx0 + r, by0 + r, r, math.pi, 1.5 * math.pi)
        cb.close_path()
        cb.set_source_rgba(*hexrgb(sp["box_color"]), sp["box_alpha"])
        cb.fill()
        base = Image.alpha_composite(base, surf_to_img(s_box))
        tx0, tx1 = bx0, bx1
    alpha = text_img.getchannel("A")
    if sp["glow"]:                                        # Leuchten: weicher Schein in der Textfarbe
        for rad, k in ((px * 0.35, 0.9), (px * 0.12, 0.9)):
            g = alpha.filter(ImageFilter.GaussianBlur(rad)).point(lambda v, k=k: min(255, int(v * k * 1.6)))
            col = Image.new("RGBA", (W, H), tuple(int(c * 255) for c in hexrgb(sp["color"])) + (0,))
            col.putalpha(g)
            base = Image.alpha_composite(base, col)
    if sp["shadow"] > 0.01:                               # weicher Schatten leicht nach unten
        sh = alpha.filter(ImageFilter.GaussianBlur(px * 0.08)).point(lambda v: int(v * sp["shadow"] * 0.85))
        off = Image.new("L", (W, H), 0)
        off.paste(sh, (0, int(px * 0.05)))
        blk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        blk.putalpha(off)
        base = Image.alpha_composite(base, blk)
    base = Image.alpha_composite(base, text_img)
    os.makedirs(TEXT_DIR, exist_ok=True)
    base.save(out + ".part.png")
    os.replace(out + ".part.png", out)
    span = (max(0.0, tx0 / W), min(1.0, tx1 / W))
    json.dump(list(span), open(meta, "w"))
    return out, span


WHISPER_PY = os.path.expanduser("~/.local/share/scourge-whisper/venv/bin/python")
WHISPER_MODEL = "large-v3-turbo"
SUB_DIR = os.path.expanduser("~/.cache/scourge/untertitel")
SUB_STYLES = {   # Name, Schrift, Größe (Anteil kurze Seite), fett, GROSS, Farbe, Hervorhebung, Kontur, Schatten, Kasten,
                 # Zeichen je Zeile, Wörter je Zeile (0 = beliebig), Abstand
    "words": ("Wort für Wort", dict(font="Anton", size=0.11, bold=False, upper=True, color="#ffffff", hi="#ffd23f",
                                    outline=0.08, shadow=0.035, box=False, maxc=18, maxw=3, spacing=0.0, pos="lower")),
    "classic": ("Klassisch", dict(font="Adwaita Sans", size=0.048, bold=True, upper=False, color="#ffffff", hi=None,
                                  outline=0.05, shadow=0.025, box=False, maxc=42, maxw=0, spacing=0.0, pos="bottom")),
    "box": ("Kasten", dict(font="Adwaita Sans", size=0.044, bold=True, upper=False, color="#ffffff", hi=None,
                           outline=0.28, shadow=0.0, box=True, maxc=40, maxw=0, spacing=0.0, pos="bottom")),
    "cinema": ("Kino", dict(font="Noto Serif Display", size=0.044, bold=False, upper=False, color="#f6f1e7", hi=None,
                            outline=0.025, shadow=0.02, box=False, maxc=46, maxw=0, spacing=0.06, pos="bottom")),
}
SUB_POS = {"bottom": ("Unten", 2, 0.07), "lower": ("Unteres Drittel", 2, 0.24), "mid": ("Mitte", 5, 0.0),
           "top": ("Oben", 8, 0.07)}


def sub_chunk(words, style):
    """Wörter → Zeilen: Umbruch an Satzzeichen, Sprechpausen (> 0,6 s), Länge und Dauer (≤ 5 s)."""
    st = SUB_STYLES[style][1]
    maxc, maxw = st["maxc"] * (1 if st["maxw"] else 2), st["maxw"]
    cues, cur = [], []

    def flush():
        if cur:
            cues.append({"t0": cur[0][0], "t1": cur[-1][1], "text": " ".join(w[2] for w in cur), "w": [list(w) for w in cur]})
            cur.clear()
    for w in words:
        if cur:
            chars = len(" ".join(x[2] for x in cur)) + 1 + len(w[2])
            gap = w[0] - cur[-1][1]
            end = cur[-1][2][-1:] in ".?!…" and len(cur) > 1
            if chars > maxc or gap > 0.6 or w[1] - cur[0][0] > 5.0 or (maxw and len(cur) >= maxw) or end or \
                    (maxw and cur[-1][2][-1:] in ",;:"):
                flush()
        cur.append(w)
    flush()
    for a, b in zip(cues, cues[1:]):                     # etwas länger stehen lassen, ohne die nächste zu überdecken
        a["t1"] = min(b["t0"], a["t1"] + 0.35)
    if cues:
        cues[-1]["t1"] += 0.35
    for k, c in enumerate(cues):
        c["id"] = k + 1
    return cues


def _ass_time(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _ass_col(h, alpha=0):
    h = h.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def sub_events(subs):
    """Untertitel → Ereignisse [(start, ende, ASS-Text)] – bei „Wort für Wort“ eines je Wort (das aktuelle leuchtet)."""
    st = SUB_STYLES[subs.get("style", "classic")][1]
    up = (lambda x: x.upper()) if st["upper"] else (lambda x: x)
    esc = lambda x: up(x).replace("\\", "").replace("{", "(").replace("}", ")")
    out = []
    for c in subs.get("cues", []):
        words = c.get("w") or []
        if st["hi"] and words and " ".join(w[2] for w in words) == c["text"]:
            for k, w in enumerate(words):
                t1 = words[k + 1][0] if k + 1 < len(words) else c["t1"]
                txt = " ".join((f"{{\\c{_ass_col(st['hi'])}&}}{esc(x[2])}{{\\c{_ass_col(st['color'])}&}}" if j == k else esc(x[2]))
                               for j, x in enumerate(words))
                out.append((w[0] if k else c["t0"], t1, txt))
        else:
            t = esc(c["text"])
            if not st["maxw"] and len(t) > st["maxc"]:   # zwei Zeilen, Umbruch nahe der Mitte
                sp = [i for i, ch in enumerate(t) if ch == " "]
                if sp:
                    i = min(sp, key=lambda i: abs(i - len(t) / 2))
                    t = t[:i] + "\\N" + t[i + 1:]
            out.append((c["t0"], c["t1"], t))
    return out


def subs_ass(subs, W, H):
    """ASS-Datei für ffmpeg (Export) und die Vorschaubilder – zwischengespeichert nach Inhalt."""
    st = SUB_STYLES[subs.get("style", "classic")][1]
    pos = SUB_POS[subs.get("pos") or st["pos"]]
    fs = st["size"] * min(W, H) * subs.get("size", 1.0)
    border = 3 if st["box"] else 1
    back = _ass_col("#000000", 0x55) if st["box"] else _ass_col("#000000", 0x60)
    outline_col = _ass_col("#000000", 0x55) if st["box"] else _ass_col("#000000")
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding\n"
            f"Style: S,{st['font']},{fs:.1f},{_ass_col(st['color'])},{_ass_col(st['color'])},{outline_col},{back},"
            f"{-1 if st['bold'] else 0},0,0,0,100,100,{st['spacing'] * fs:.1f},0,{border},{st['outline'] * fs:.1f},"
            f"{st['shadow'] * fs:.1f},{pos[1]},{int(W * 0.06)},{int(W * 0.06)},{int(pos[2] * H)},1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    body = "".join(f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},S,,0,0,0,,{t}\n" for a, b, t in sub_events(subs) if b > a)
    txt = head + body
    out = os.path.join(SUB_DIR, hashlib.md5(txt.encode()).hexdigest()[:16] + ".ass")
    if not os.path.exists(out):
        os.makedirs(SUB_DIR, exist_ok=True)
        with open(out + ".part", "w") as f:
            f.write(txt)
        os.replace(out + ".part", out)
    return out


FACE_MODEL = os.path.expanduser("~/.local/share/scourge-whisper/modelle/face_detection_yunet_2023mar.onnx")
MASK_MODES = {"blur": ("Verwischen", "󰂵"), "pixel": ("Verpixeln", "󰕰"), "black": ("Schwarz", "󰝤")}


def mask_box(m, it, T):
    """Fläche zur Projektzeit T: (Mitte x, Mitte y, Breite, Höhe) als Anteil des Bildes. Mitlaufend: linear zwischen
    den Punkten (Quellzeit)."""
    tr = m.get("track")
    if not tr:
        return m["box"]
    ts = it["s"] + (T - it["pos"])
    if ts <= tr[0][0]:
        return tr[0][1:]
    for a, b in zip(tr, tr[1:]):
        if ts < b[0]:
            u = (ts - a[0]) / max(1e-6, b[0] - a[0])
            return [a[k] + (b[k] - a[k]) * u for k in range(1, 5)]
    return tr[-1][1:]


def mask_sigma(m, H):
    """Weich verwischen: Sigma in Pixeln; Verpixeln: Blockgröße in Pixeln."""
    return (0.012 + 0.05 * m.get("s", 0.5)) * H


def mask_filter(m, it, W, H, fps, n, src, dst):
    """Filtergraph-Teile für eine Fläche: Ausschnitt → verwischen/verpixeln/schwärzen (oval: Alpha) → zurück aufs Bild.
    Mitlaufend: Lage je Punkt per sendcmd (crop/overlay können x/y während des Laufs ändern)."""
    ln = it["e"] - it["s"]
    boxes = [p[1:] for p in m["track"]] if m.get("track") else [m["box"]]
    bw = max(b[2] for b in boxes)
    bh = max(b[3] for b in boxes)
    CW, CH = max(2, int(bw * W / 2) * 2), max(2, int(bh * H / 2) * 2)
    cx, cy, _w, _h = boxes[0]
    x0, y0 = int(cx * W - CW / 2), int(cy * H - CH / 2)
    mode = m.get("mode", "blur")
    if mode == "blur":
        fx = f"gblur=sigma={mask_sigma(m, H):.2f}:steps=3"
    elif mode == "pixel":
        b = max(2.0, mask_sigma(m, H))
        fx = f"scale={max(1, int(CW / b))}:{max(1, int(CH / b))}:flags=area,scale={CW}:{CH}:flags=neighbor"
    else:
        fx = "lutyuv=y=16:u=128:v=128"
    if m.get("shape") == "oval":
        fx += ",format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*lte(pow((X-W/2)/(W/2),2)+pow((Y-H/2)/(H/2),2),1)'"
    en = f"between(t,{it['pos']:.4f},{it['pos'] + ln:.4f})"
    cmds = ""
    if m.get("track"):
        lines = []
        for p_ in m["track"]:
            t = it["pos"] + p_[0] - it["s"]
            if it["pos"] - 0.2 <= t <= it["pos"] + ln + 0.2:
                xx, yy = int(p_[1] * W - CW / 2), int(p_[2] * H - CH / 2)
                lines.append(f"{max(0.0, t):.3f} crop@mc{n} x {max(0, xx)};{max(0.0, t):.3f} crop@mc{n} y {max(0, yy)};"
                             f"{max(0.0, t):.3f} overlay@mo{n} x {xx};{max(0.0, t):.3f} overlay@mo{n} y {yy}")
        cmds = "sendcmd=c='" + ";".join(lines) + "',"
    return [f"{src}split=2[mk{n}a][mk{n}b]",
            f"[mk{n}b]{cmds}crop@mc{n}=w={CW}:h={CH}:x={max(0, x0)}:y={max(0, y0)},{fx}[mk{n}c]",
            f"[mk{n}a][mk{n}c]overlay@mo{n}=x={x0}:y={y0}:enable='{en}'{dst}"]


SILENCE_DB = {"quiet": ("Leise", -45), "normal": ("Normal", -35), "loud": ("Laut", -28)}   # ab wann es „Stille“ ist


def find_silence(path, s, e, db, min_len=0.5):
    """Stille Abschnitte im Ton [s, e] (Quellzeit) – ffmpeg silencedetect."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", path, "-vn",
                        "-af", f"silencedetect=noise={db}dB:d={min_len}", "-f", "null", "-"], capture_output=True, text=True)
    out, start = [], None
    for line in r.stderr.splitlines():
        if "silence_start:" in line:
            start = float(line.split("silence_start:")[1].split()[0])
        elif "silence_end:" in line and start is not None:
            end = float(line.split("silence_end:")[1].split()[0])
            out.append((s + max(0.0, start), s + end))
            start = None
    if start is not None:
        out.append((s + max(0.0, start), e))
    return out


def find_scenes(path, s, e, thr=0.3):
    """Szenenwechsel (Quellzeit) im Bereich [s, e]."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", path, "-an",
                        "-vf", f"scale=320:-2,select='gt(scene,{thr})',showinfo", "-f", "null", "-"], capture_output=True, text=True)
    return [s + float(l.split("pts_time:")[1].split()[0]) for l in r.stderr.splitlines() if "pts_time:" in l]


def stab_bake(c, s, e, strength, progress):
    """Verwackeltes Video ruhig stellen (vidstab, zwei Durchgänge) → neuer Clip."""
    key = json.dumps([c["path"], os.stat(c["path"]).st_mtime_ns, round(s, 3), round(e, 3), strength])
    out = os.path.join(TEMPO_DIR, "stab-" + hashlib.sha1(key.encode()).hexdigest()[:16] + ".mp4")
    if os.path.exists(out):
        return out
    os.makedirs(TEMPO_DIR, exist_ok=True)
    trf = out + ".trf"
    smooth = {1: 12, 2: 30}[strength]
    passes = (["-vf", f"vidstabdetect=shakiness=6:accuracy=15:result={trf}", "-f", "null", "-"],
              ["-vf", f"vidstabtransform=input={trf}:smoothing={smooth}:optzoom=1:interpol=bicubic,unsharp=5:5:0.5:3:3:0.2,"
                      f"format={'yuv420p10le' if c.get('bits', 8) > 8 else 'yuv420p'}",
               "-c:v", "libx264", "-crf", "14", "-preset", "medium"] +
              (["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"] if c.get("hdr") else []) +
              (["-c:a", "aac", "-b:a", "192k"] if c.get("has_audio") else ["-an"]) + ["-movflags", "+faststart", out + ".part.mp4"])
    for k, args in enumerate(passes):
        p_ = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-nostats", "-progress", "pipe:1", "-ss", f"{s:.3f}",
                               "-t", f"{e - s:.3f}", "-i", c["path"]] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in p_.stdout:
            if line.startswith("out_time_us="):
                try:
                    progress((k + int(line.split("=")[1]) / 1e6 / max(0.1, e - s)) / 2)
                except ValueError:
                    pass
        err = p_.stderr.read()
        if p_.wait() != 0:
            raise RuntimeError((err.strip().splitlines() or ["?"])[-1][:120])
    os.replace(out + ".part.mp4", out)
    try:
        os.unlink(trf)
    except OSError:
        pass
    return out


def key_bake(c, s, e, color, sim, blend, progress):
    """Greenscreen: Farbe ausstanzen (mit Farbsaum-Entfernung bei Grün/Blau) → Clip mit Transparenz (VP9 + Alpha)."""
    key = json.dumps([c["path"], os.stat(c["path"]).st_mtime_ns, round(s, 3), round(e, 3), color, round(sim, 3),
                      round(blend, 3)])
    out = os.path.join(TEMPO_DIR, "key-" + hashlib.sha1(key.encode()).hexdigest()[:16] + ".webm")
    if os.path.exists(out):
        return out
    os.makedirs(TEMPO_DIR, exist_ok=True)
    spill = {"#00ff00": "green", "#0000ff": "blue"}.get(color.lower())
    vf = f"chromakey=0x{color.lstrip('#')}:{sim:.3f}:{blend:.3f}"
    if spill:
        vf += f",format=gbrap,despill=type={spill}:mix=0.6:expand=0.1"
    vf += ",format=yuva420p"
    cmd = ["ffmpeg", "-v", "error", "-y", "-nostats", "-progress", "pipe:1", "-ss", f"{s:.3f}", "-t", f"{e - s:.3f}",
           "-i", c["path"], "-vf", vf, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "16", "-b:v", "0",
           "-auto-alt-ref", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4",
           "-g", "15"]                                   # oft Schlüsselbilder: Springen in der Vorschau trifft das Bild
    cmd += (["-c:a", "libopus", "-b:a", "160k"] if c.get("has_audio") else ["-an"]) + [out + ".part.webm"]
    p_ = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in p_.stdout:
        if line.startswith("out_time_us="):
            try:
                progress(int(line.split("=")[1]) / 1e6 / max(0.1, e - s))
            except ValueError:
                pass
    err = p_.stderr.read()
    if p_.wait() != 0:
        raise RuntimeError((err.strip().splitlines() or ["?"])[-1][:120])
    os.replace(out + ".part.webm", out)
    return out


def ffmpeg_inputs(sources):
    """Eingänge für ffmpeg: Bilder laufen als Endlos-Standbild (-loop 1)."""
    out = []
    for c in sources:
        out += (["-loop", "1", "-i", c["file"]] if c.get("img") else
                (["-c:v", "libvpx-vp9", "-i", c["path"]] if c.get("vp9a") else ["-i", c["path"]]))   # VP9-Alpha nur mit libvpx
    return out
I = {k: chr(v) for k, v in dict(
    music=0xF075A, video=0xF0567, split=0xF0190, delete=0xF01B4, dup=0xF0191, copy=0xF018F, paste=0xF0192,
    fit=0xF18F4, restore=0xF099B, magnet=0xF0347, ripple=0xF084C, loop=0xF0456, mute=0xF0581, vol=0xF057E,
    new=0xF1708, save=0xF0818, folder=0xF0770, fill=0xF0616, fitin=0xF0EF6, web=0xF059F, gif=0xF0D78,
    export=0xF0207, pointer=0xF01C0, play=0xF040A, pause=0xF03E4, first=0xF04AE, back=0xF04D5, fwd=0xF04D7,
    last=0xF04AD, undo=0xF054C, redo=0xF044E, zoom=0xF034B, add=0xF0419, aspect=0xF0A24, youtube=0xF05C3, film=0xF0230).items()}


def ytdlp():
    """yt-dlp: das von musicalist (wird dort aktuell gehalten, deno liegt daneben), sonst das vom System."""
    own = os.path.expanduser("~/.local/share/rice-apps/music/venv/bin/yt-dlp")
    return own if os.access(own, os.X_OK) else shutil.which("yt-dlp")


def fmt(t, frac=True):
    t = max(0.0, t)
    m, s = divmod(t, 60)
    h, m = divmod(int(m), 60)
    core = f"{h}:{m:02d}:{int(s):02d}" if h else f"{m}:{int(s):02d}"
    return core + (f".{int((s % 1) * 10)}" if frac else "")


_RETIRED = []  # alte Videos, die noch kurz am Leben bleiben müssen
_MIRRORS = weakref.WeakSet()   # weitere Gtk.Picture, die dieselben Videos zeigen (Vollbild-Vorschau)


def retire_media(media, picture):
    """Ein Video sicher loswerden. Sofortiges Freigeben, während GTK noch ein Bild davon zeichnet,
    ließ Scourge abstürzen. Deshalb: anhalten, aus der Anzeige nehmen, erst nach 3 s schließen."""
    if not media:
        return
    try:
        media.pause()
    except Exception:
        pass
    for pic in ([picture] if picture is not None else []) + list(_MIRRORS):   # Vollbild zeigt dasselbe Video
        if pic.get_paintable() is media:
            pic.set_paintable(None)
        if hasattr(pic, "drop"):
            pic.drop(media)
    _RETIRED.append(media)

    def close():
        try:
            media.clear()
        except Exception:
            pass
        GLib.timeout_add(2000, lambda: (_RETIRED.remove(media) if media in _RETIRED else None, False)[-1])
        return False
    GLib.timeout_add(3000, close)


def surface_from_png(data):
    return cairo.ImageSurface.create_from_png(io.BytesIO(data)) if data else None


_PROXY_LOCK = threading.Lock()
_STRIP_SEM = threading.BoundedSemaphore(2)   # je ffmpeg auf 4K-HEVC ~650 MB – viele Videos parallel = OOM-Killer


def needs_proxy(c):
    """Würde GStreamer beim Abspielen ins Stocken kommen? (4K, HDR, 10-bit – z. B. Pixel-Handyvideos)"""
    return c["has_video"] and not c.get("img") and (c["w"] * c["h"] > 1920 * 1088 or c.get("hdr") or c.get("bits", 8) > 8)


def proxy_path(path):
    st = os.stat(path)
    key = hashlib.sha1(f"{path}|{st.st_size}|{st.st_mtime_ns}|{PROXY_SHORT}".encode()).hexdigest()[:16]
    return os.path.join(PROXY_DIR, key + ".mp4")


def prune_proxies(days=30):
    """Vorschau-Kopien, die einen Monat nicht gebraucht wurden, weg (Cache wächst sonst ewig)."""
    cut = time.time() - days * 86400
    for n in os.listdir(PROXY_DIR):
        f = os.path.join(PROXY_DIR, n)
        try:
            if os.path.getatime(f) < cut and os.path.getmtime(f) < cut:
                os.unlink(f)
        except OSError:
            pass


class Stage(grade.GradedPicture):
    """Vorschau mit Ebenen. Ohne Ebenen ein normales Bild (schnell, wie bisher); mit Ebenen zeichnet sie jedes
    Stück unter dem Abspielkopf selbst – verschoben, skaliert, gedreht, zugeschnitten, durchsichtig."""

    def __init__(self, page, **kw):
        super().__init__(**kw)
        self._page = weakref.ref(page)
        self.layers = []          # [(paintable, item)] von unten nach oben
        self._sigs = []
        self.outline = True       # markiertes Stück umrahmen (nur in der Hauptvorschau)

    def set_layers(self, layers):
        for pt, h in self._sigs:
            pt.disconnect(h)
        uniq = {id(pt): pt for pt, _ in layers}.values()
        self._sigs = [(pt, pt.connect("invalidate-contents", lambda *_: self.queue_draw())) for pt in uniq]
        self.layers = layers
        self.queue_draw()

    def drop(self, media):
        if any(pt is media for pt, _ in self.layers):
            self.set_layers([(pt, it) for pt, it in self.layers if pt is not media])

    def has_content(self):
        return bool(self.layers) or self.get_paintable() is not None

    def _content_rect(self):
        if self.layers:
            return 0, 0, self.get_width(), self.get_height()
        return super()._content_rect()

    def geom(self, pt, it, t=None):
        page = self._page()
        c = page.sources[it["src"]]
        ar = (pt.get_intrinsic_aspect_ratio() if pt else 0) or ((c["w"] / c["h"]) if c.get("w") and c.get("h") else 16 / 9)
        return layer_geom(ar, t or tf_at(it, page.playhead), self.get_width(), self.get_height(), page.proj["fill"])

    def draw_content(self, snap):
        if not self.layers:
            return Gtk.Picture.do_snapshot(self, snap)
        W, H = self.get_width(), self.get_height()
        snap.push_clip(Graphene.Rect().init(0, 0, W, H))
        page = self._page()
        T = page.playhead
        fxs = getattr(page, "_fx", {}) if self.outline is not None else {}
        for pt, it in self.layers:
            self._draw_one(snap, pt, it, T, W, H, fxs, page)
        for k, (pt, it) in enumerate(self.layers):          # Unkenntlich machen: Fläche verwischt/verpixelt/schwarz
            for m in it.get("masks") or []:
                bx = mask_box(m, it, T)
                r = Graphene.Rect().init((bx[0] - bx[2] / 2) * W, (bx[1] - bx[3] / 2) * H, bx[2] * W, bx[3] * H)
                if m.get("shape") == "oval":
                    sz = Graphene.Size().init(bx[2] * W / 2, bx[3] * H / 2)
                    snap.push_rounded_clip(Gsk.RoundedRect().init(r, sz, sz, sz, sz))
                else:
                    snap.push_clip(r)
                if m.get("mode") == "black":
                    blk = Gdk.RGBA()
                    blk.parse("#000000")
                    snap.append_color(blk, r)
                else:                                     # Vorschau: Verpixeln als starke Unschärfe angedeutet
                    snap.push_blur(2 * mask_sigma(m, H) * (1.0 if m.get("mode", "blur") == "blur" else 0.6))
                    for pt2, it2 in self.layers[:k + 1]:
                        self._draw_one(snap, pt2, it2, T, W, H, fxs, page)
                    snap.pop()
                snap.pop()
        snap.pop()

    def _draw_one(self, snap, pt, it, T, W, H, fxs, page):
        """Eine Ebene zeichnen (Lage, Übergang, Angleichen)."""
        t = tf_at(it, T)
        fx = fxs.get(it["id"], {})
        op = max(0.0, t["op"] * fx.get("a", 1.0))
        cc = it.get("cc")
        if cc and op > 0.002:                           # Farbe angleichen: Verstärkung + Versatz je Kanal
            grade.push_op(snap, ("m", [[cc["g"][i] if i == j else 0.0 for j in range(3)] for i in range(3)], cc["o"]))
        if op > 0.002:
            cx, cy, cw, ch, fw, fh, ox, oy = self.geom(pt, it, t)
            blur = fx.get("b", 0) * H                       # Sigma in Pixeln (wie gblur im Export)
            bh = fx.get("bh", 0) * W
            if blur > 0.3:
                snap.push_blur(2 * blur)                   # GTK: Radius = 2·Sigma
            if op < 0.999:
                snap.push_opacity(op)
            n = 17 if bh > 0.5 else 1                      # Wischschwenk: Bild waagrecht verwischen
            offs = [bh * (4 * k / (n - 1) - 2) for k in range(n)] if n > 1 else [0.0]
            wts = [math.exp(-o * o / (2 * bh * bh)) for o in offs] if n > 1 else [1.0]
            snap.save()
            snap.translate(Graphene.Point().init(cx + fx.get("x", 0) * W, cy + fx.get("y", 0) * H))
            if fx.get("z", 1) != 1:
                snap.scale(fx["z"], fx["z"])
            if t["rot"]:
                snap.rotate(t["rot"])
            if t["flip"]:
                snap.scale(-1, 1)
            wv = fx.get("w")
            if wv is not None:                              # Aufdecken: sichtbar bis zu diesem Anteil des Textes
                x0_, x1_ = page.sources[it["src"]].get("span", (0.0, 1.0))
                snap.push_clip(Graphene.Rect().init(-cw / 2, -ch / 2, cw * (x0_ + (x1_ - x0_) * max(0.0, min(1.0, wv))), ch))
            else:
                snap.push_clip(Graphene.Rect().init(-cw / 2, -ch / 2, cw, ch))   # Kante bleibt hart wie im Export
            acc_w = 0.0
            for o, w_ in zip(offs, wts):
                acc_w += w_
                if n > 1:
                    snap.push_opacity(w_ / acc_w)          # gewichteter Mittelwert (Gauß) der Kopien
                snap.save()
                snap.translate(Graphene.Point().init(ox + o, oy))
                pt.snapshot(snap, fw, fh)
                snap.restore()
                if n > 1:
                    snap.pop()
            snap.pop()
            snap.restore()
            if op < 0.999:
                snap.pop()
            if blur > 0.3:
                snap.pop()
        if cc and op > 0.002:
            snap.pop()
        if "c" in fx and fx["c"][1] > 0.002:                # Schwarz-/Weißblende über dem Bild
            col = Gdk.RGBA()
            col.parse(fx["c"][0])
            col.alpha = min(1.0, fx["c"][1])
            snap.append_color(col, Graphene.Rect().init(0, 0, W, H))

    def do_snapshot(self, snap):
        grade.GradedPicture.do_snapshot(self, snap)
        page = self._page()
        tex = page.sub_texture(page.playhead) if page and self.layers is not None else None
        if tex is not None:
            tex.snapshot(snap, self.get_width(), self.get_height())
        it = page.sel if page and self.outline and not page.playing else None
        m = next((x for x in (it or {}).get("masks") or [] if x.get("id") == getattr(page, "mask_sel", None)), None)
        if m is not None and it["pos"] <= page.playhead <= it["pos"] + page.length(it):
            W, H = self.get_width(), self.get_height()
            bx = mask_box(m, it, page.playhead)
            x0, y0, bw, bh = (bx[0] - bx[2] / 2) * W, (bx[1] - bx[3] / 2) * H, bx[2] * W, bx[3] * H
            col = Gdk.RGBA()
            col.parse("#33ddff")
            for x, y, w, h in ((x0, y0, bw, 2), (x0, y0 + bh - 2, bw, 2), (x0, y0, 2, bh), (x0 + bw - 2, y0, 2, bh)):
                snap.append_color(col, Graphene.Rect().init(x, y, max(1, w), max(1, h)))
            return
        if not it or tf_identity(it):
            return
        pt = next((p for p, i in self.layers if i is it), None)
        if pt is None:
            return
        t = tf_at(it, page.playhead)
        cx, cy, cw, ch, *_ = self.geom(pt, it, t)
        snap.save()
        snap.translate(Graphene.Point().init(cx, cy))
        if t["rot"]:
            snap.rotate(t["rot"])
        acc = Gdk.RGBA()
        acc.parse("#ffcc33")
        b = 2.0                                          # vier Streifen (ein Rahmen-Knoten ließ das Bild schwarz werden)
        for x, y, w, h in ((-cw / 2, -ch / 2, cw, b), (-cw / 2, ch / 2 - b, cw, b),
                           (-cw / 2, -ch / 2, b, ch), (cw / 2 - b, -ch / 2, b, ch)):
            if w > 0 and h > 0:
                snap.append_color(acc, Graphene.Rect().init(x, y, w, h))
        snap.restore()


class CutterPage(cutedit.EditMixin, Gtk.Box):
    title = "Video schneiden"
    subtitle = ""

    def __init__(self, tab):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.tab = tab
        self.sources = []       # [{path, dur, fps, has_video, has_audio, w, h, thumbs, wave, media, play}]
        self.items = []         # [{id, src, s, e, pos, lane}]  – Stücke auf der Zeitleiste
        self._edge_id = None    # läuft, solange am Rand der Zeitleiste gezogen wird
        self._sought = {}       # Player → Zeitpunkt des letzten Sprungs
        self.flags = ["", ""]   # je Spur: m = aus/stumm, s = solo, l = gesperrt
        self.tracks = [1, 1]    # Bildspuren (lane 0 = oberste), darunter Tonspuren
        self.path = None
        self.sel = None         # ausgewähltes Stück (dict) oder None
        self.undo_stack = []
        self.redo_stack = []
        self.clipboard = None
        self._vol_lock = False
        self.dirty = False      # Änderungen seit dem letzten Zwischenspeichern
        self.draft_id = None
        self.dur = 0.0          # Länge = Ende des letzten Stücks
        self.span = 10.0        # sichtbare Zeitspanne der Zeitleiste
        self.fps = 30.0
        self.has_audio = self.has_video = False
        self.zoom = 1.0
        self._zlock = False
        self.playhead = 0.0
        self.playing = False
        self.loop = True
        self.magnet = True
        self.mark_sel = None    # id des markierten Markers
        self.project_file = None
        self.tall = False       # rechte untere Ecke: Werkzeuge statt Zeitleiste
        self.ui_k = self.lane_k = 1.0
        self._ui_timer = None
        self._hover_snap = self._hover_edge = None
        self.markers = []       # [{id, t, name}] – Projekt-Marker auf dem Lineal
        self.picked = set()     # weitere markierte Stücke (ids, Umschalt+Klick) zusätzlich zu self.sel
        self._next_grp = 1
        self.tool = "drag"
        self.fs = None          # Vollbild-Vorschau (FullPreview) oder None
        self._fx = {}           # Übergangs-Wirkung je Stück-id zur aktuellen Zeit
        self._duck_now = 1.0    # Musik-Faktor fürs Ducking (Vorschau, geglättet)
        self.subs = {"on": True, "style": "classic", "pos": None, "size": 1.0, "cues": [], "words": [], "lang": "auto"}
        self._sub_tex = {}      # (ass, Zeitpunkt) → Gdk.Texture (Vorschau)
        self._sub_queue = []
        self._sub_busy = False
        self._duck_t = None
        self.shuttle = 0        # J/K/L: 0 = Stopp, 1 = normal abspielen, sonst Tempo (negativ = rückwärts)
        self._sh_id = None
        self._k_down = False
        self._used = None       # welche Quellen liegen auf der Zeitleiste (für die Mediathek-Markierung)
        self.cur_src = None     # Quelle, deren Player gerade im Bild steht
        self._driving = {}      # Quelle → Stück-id, das ihren Player gerade steuert
        self._tick_id = None
        self._t0 = self._T0 = 0.0
        self._next_id = 1
        self._drag = None
        self._snap_x = None
        self._hover_x = None
        self.load_token = 0
        self._tl_pending = None
        self.tl_h = 180
        self.grade = grade.look("Neutral")
        self._glock = False
        self.yt_busy = False
        self.proj = dict(PROJ_DEFAULT)
        try:
            import settings_menu
            self.proj |= {k: v for k, v in (settings_menu.get("cutter_project", {}) or {}).items() if k in PROJ_DEFAULT}
        except Exception:
            pass
        try:
            import settings_menu
            self.tl_h = int(max(100, min(520, float(settings_menu.get("timeline_h", 180)))))
            self.ui_k = max(0.6, min(1.4, float(settings_menu.get("cutter_ui", 1.0))))
            self.lane_k = max(0.5, min(4.0, float(settings_menu.get("cutter_lane", 1.0))))
            self.tall = bool(settings_menu.get("cutter_tall", False))
        except Exception:
            pass
        self.build()
        EXPORTS.listen(self.on_queue)
        self.on_queue()

    @property
    def exporting(self):
        return EXPORTS.busy()

    # ================= Aufbau =================
    # Wie iMovie/Final Cut: links Vorschau im Projektformat, rechts Inspektor mit Reitern (Medien, Schnitt, …),
    # darunter eine Transportleiste und die Zeitleiste. Funktionen als Kacheln statt langer Listen.
    def build(self):
        self.proj_btns = {}           # Kacheln der Projekt-Einstellungen (Format- und Ton-Reiter)
        self.custom_rows = {}
        self.add_css_class("cut-page")
        # Gitter: Vorschau | Werkzeuge, darunter Leiste, Griff, Zeitleiste. set_tall() verteilt die rechte untere Ecke
        self.grid_root = Gtk.Grid(row_spacing=8, column_spacing=14, vexpand=True)
        self.append(self.grid_root)

        # --- Vorschau: Leinwand im Projektformat
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, vexpand=True, margin_start=16)
        self.grid_root.attach(center, 0, 0, 1, 1)
        self.picture = Stage(self, content_fit=Gtk.ContentFit.COVER, can_shrink=True, hexpand=True, vexpand=True)
        sd = Gtk.GestureDrag()                          # in der Vorschau ziehen = Ebene verschieben
        sd.connect("drag-begin", self.stage_drag_begin)
        sd.connect("drag-update", self.stage_drag_update)
        sd.connect("drag-end", lambda *_: setattr(self, "_sdrag", None))
        self.picture.add_controller(sd)
        ss = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        ss.connect("scroll", self.stage_scroll)
        self.picture.add_controller(ss)
        self.audio_hint = Gtk.Label(label="", visible=False, wrap=True, max_width_chars=40)
        self.audio_hint.add_css_class("audio-hint")
        canvas = Gtk.Overlay(child=self.picture, overflow=Gtk.Overflow.HIDDEN)
        canvas.add_css_class("cut-canvas")
        canvas.add_overlay(self.audio_hint)
        self.proxy_lbl = Gtk.Label(visible=False, halign=Gtk.Align.START, valign=Gtk.Align.END,
                                   margin_start=10, margin_bottom=10)
        self.proxy_lbl.add_css_class("cut-badge")
        canvas.add_overlay(self.proxy_lbl)
        self.grid_area = Gtk.DrawingArea(can_target=False, visible=False)
        self.grid_area.set_draw_func(self.draw_grid)
        canvas.add_overlay(self.grid_area)
        self.aspect = Gtk.AspectFrame(ratio=16 / 9, obey_child=False, child=canvas, hexpand=True, vexpand=True,
                                      margin_top=6, margin_bottom=6)
        stage = Gtk.Overlay(child=self.aspect, hexpand=True, vexpand=True)
        self.empty = self.build_empty()
        stage.add_overlay(self.empty)
        center.append(stage)

        # --- Inspektor
        insp = self.insp = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=False, margin_end=16)
        insp.set_size_request(330, -1)
        self.grid_root.attach(insp, 1, 0, 1, 1)
        self.insp_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        seg = Gtk.Box(homogeneous=True)
        seg.add_css_class("linked")
        group = None
        self.insp_btns = {}
        for key, label in (("media", "Medien"), ("edit", "Schnitt"), ("clip", "Clip"), ("ton", "Ton"), ("look", "Look"),
                           ("format", "Format"), ("export", "Export")):
            b = Gtk.ToggleButton(label=label, focus_on_click=False)
            b.add_css_class("pb"); b.add_css_class("seg")
            if group:
                b.set_group(group)
            group = group or b
            b.connect("toggled", lambda btn, key=key: btn.get_active() and self.insp_stack.set_visible_child_name(key))
            seg.append(b)
            self.insp_btns[key] = b
        insp.append(seg)
        insp.append(self.insp_stack)

        def page(key):
            sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            sc.set_child(box)
            self.insp_stack.add_named(sc, key)
            return box

        # Reiter „Medien“
        c = self.card(page("media"), "Mediathek")
        self.clip_list = Gtk.Box()
        c.append(self.clip_list)
        self.yt_entry = Gtk.Entry(placeholder_text="YouTube-Link einfügen …", hexpand=True)
        self.yt_entry.add_css_class("pb")
        self.yt_entry.connect("activate", lambda *_: self.yt_add(audio=True))
        c.append(self.yt_entry)
        c.append(self.grid([self.tile(I["music"], "Als Musik", lambda: self.yt_add(audio=True),
                                      "Ton als MP3 laden und unter das Video legen (Enter)"),
                            self.tile(I["video"], "Als Video", lambda: self.yt_add(audio=False),
                                      "Video als MP4 laden und hinten anhängen")], cols=2))
        self.yt_lbl = self.note("")
        self.yt_lbl.set_visible(False)
        c.append(self.yt_lbl)
        self.handy_card = self.card(self.insp_stack.get_child_by_name("media").get_child().get_child(), "Vom Handy")
        self.handy_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.handy_card.append(self.handy_box)
        self._handy_mon = None
        self.refresh_handy()

        # Reiter „Schnitt“: Werkzeuge als Kacheln
        p = page("edit")
        c = self.card(p, "Werkzeuge")
        c.append(self.grid([
            self.tile(I["split"], "Teilen", lambda: self.split(announce=True), "Am Abspielkopf teilen (S)"),
            self.tile(I["delete"], "Löschen", self.delete_sel, "Markiertes Stück löschen, die Lücke bleibt (Entf)"),
            self.tile(I["ripple"], "Entfernen", self.remove_sel,
                      "Markiertes Stück entfernen, alles danach auf der Spur rückt nach (Umschalt+Entf). "
                      "Ohne Markierung: Lücke am Abspielkopf schließen"),
            self.tile(I["dup"], "Duplizieren", self.duplicate, "Markiertes Stück dahinter einfügen (Strg+D)"),
            self.tile(chr(0xF0793), "Anfang hier", self.trim_start, "Alles vor dem Abspielkopf im Stück entfernen (I)"),
            self.tile(chr(0xF0794), "Ende hier", self.trim_end, "Alles nach dem Abspielkopf im Stück entfernen (O)"),
            self.tile(I["copy"], "Kopieren", self.copy_sel, "Markiertes Stück kopieren (Strg+C)"),
            self.tile(I["paste"], "Einfügen", self.paste, "Am Abspielkopf einfügen (Strg+V)"),
            self.tile(I["fit"], "Einpassen", self.zoom_fit, "Ganzen Schnitt zeigen (Umschalt+Z)"),
            self.tile(I["restore"], "Von vorne", self.reset, "Alle Schnitte verwerfen, die Clips bleiben"),
            self.tile("󰐃", "Marker", self.toggle_marker, "Marker am Abspielkopf setzen/entfernen (B)"),
            self.tile("󰊄", "Text", self.add_text, "Text oder Titel am Abspielkopf einfügen (Umschalt+T)"),
            self.tile("󰕪", "Gruppieren", self.group_sel, "Markierte Stücke (Umschalt+Klick) zu einer Gruppe verbinden (Strg+G)"),
            self.tile("󰕫", "Lösen", self.ungroup_sel, "Gruppe des markierten Stücks auflösen (Strg+Umschalt+G)")]))
        self.magnet_btn = self.tile(I["magnet"], "Magnetisch", lambda b: setattr(self, "magnet", b.get_active()),
                                    "Stücke rasten an Kanten und am Abspielkopf ein (N)", toggle=True, active=True)
        self.loop_btn = self.tile(I["loop"], "Schleife", lambda b: setattr(self, "loop", b.get_active()),
                                  "Nach dem Ende wieder von vorn abspielen (Strg+L)", toggle=True, active=True)
        self.grid_btn = self.tile("󰕰", "Raster", lambda b: (self.grid_area.set_visible(b.get_active()),
                                                            self.fs and self.fs.grid.queue_draw()),
                                  "Drittel-Raster und Mitte in der Vorschau (G); bei Reels/Stories/TikTok/Shorts auch die Stellen, "
                                  "die die App-Bedienung verdeckt", toggle=True)
        self.shape_new_card = c = self.card(p, "Formen")
        c.append(self.shape_tiles())
        self.build_auto_card(p)
        c = self.card(p, "Verhalten")
        c.append(self.grid([self.magnet_btn, self.loop_btn, self.grid_btn]))
        self.marker_card = self.card(p, "Marker")
        self.marker_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.marker_card.append(self.marker_box)
        self.marker_card.set_visible(False)
        c = self.card(p, "Verlauf")
        self.hist_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        c.append(self.hist_box)
        c = self.card(p, "Stück")
        self.result_lbl = Gtk.Label(xalign=0, wrap=True)
        self.result_lbl.add_css_class("note")
        c.append(self.result_lbl)
        vrow = Gtk.Box(spacing=8)
        self.mute_btn = Gtk.ToggleButton(label=I["mute"], tooltip_text="Ton dieses Stücks stumm (M)", focus_on_click=False)
        self.mute_btn.add_css_class("pb"); self.mute_btn.add_css_class("small")
        self.mute_btn.connect("toggled", lambda b: self._set_clip("mute", b.get_active()))
        self.vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 5)
        self.vol_scale.set_draw_value(True); self.vol_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self.vol_scale.set_format_value_func(lambda sc, v: f"{int(v)} %")
        self.vol_scale.set_hexpand(True); self.vol_scale.add_css_class("pb")
        self.vol_scale.set_tooltip_text("Lautstärke des markierten Stücks")
        self.vol_scale.connect("value-changed", lambda sc: self._set_clip("vol", sc.get_value() / 100))
        vrow.append(self.mute_btn); vrow.append(self.vol_scale)
        self.vol_row = vrow
        c.append(vrow)
        c = self.card(p, "Projekt")
        c.append(self.grid([
            self.tile(I["new"], "Neu", self.new_project, "Leeres Projekt beginnen (der Schnitt wird vorher gemerkt)"),
            self.tile(I["folder"], "Öffnen", self.pick_project, "Gespeichertes Projekt öffnen und weiterbearbeiten"),
            self.tile(I["save"], "Speichern", self.save_project, "Projekt speichern (Strg+S) – als .scourge-Datei, die du später wieder öffnen kannst"),
            self.tile(I["copy"], "Speichern als", self.save_project_as, "Unter neuem Namen speichern (Strg+Umschalt+S)"),
            self.tile(I["film"], "Ordner", self.open_folder, "Ordner des ersten Clips im Dateimanager zeigen")]))
        self.draft_card = self.card(p, "Zwischenstand")
        self.draft_lbl = Gtk.Label(xalign=0, wrap=True)
        self.draft_lbl.add_css_class("note")
        self.draft_card.append(self.draft_lbl)
        self.draft_btn = self.button("󰦛  Zwischenstand laden", self.load_draft, "Letzten gespeicherten Schnitt wiederherstellen")
        self.draft_card.append(self.draft_btn)
        self.draft_card.set_visible(False)

        self.build_clip_tab(page("clip"))
        self.build_ton_tab(page("ton"))

        # Reiter „Look“
        self.build_look_card(page("look"))

        # Reiter „Format“: Projekteinstellungen
        p = page("format")
        c = self.card(p, "Vorlagen")
        self.preset_btns = {}
        tiles, group = [], None
        for key, name, sub, _v, mx in PRESETS:
            b = self.tile(None, name, lambda btn, key=key: btn.get_active() and self.set_preset(key),
                          sub + (f" · bis {fmt(mx, False)}" if mx else ""), toggle=True, group=group)
            b.get_child().get_first_child().set_label({"reel": "󰕧", "story": "󰋩", "post": "󰋫", "square": "󰝤",
                                                       "tiktok": "󰎇", "shorts": "󰗃", "yt": "󰗃", "yt4k": "󰗃"}[key])
            group = group or b
            self.preset_btns[key] = b
            tiles.append(b)
        self._preset_none = Gtk.ToggleButton(group=group, visible=False)   # „keine Vorlage“ (unsichtbar)
        c.append(self.grid(tiles, cols=4))
        c.append(self._preset_none)
        c.append(self.note("Setzt Seitenverhältnis, Auflösung und Bildrate. Exportiert wird so, dass Instagram, "
                           "TikTok und YouTube das Video ohne Probleme annehmen."))
        c = self.card(p, "Seitenverhältnis")
        c.append(self.choice("aspect", [("orig", None, "Wie Clip", "Format des ersten Videos"),
                                        ("16:9", (34, 19), "Quer 16:9", "YouTube, Fernseher"),
                                        ("9:16", (16, 28), "Hochkant", "Reels, TikTok, Shorts"),
                                        ("1:1", (24, 24), "Quadrat", "Instagram-Beitrag"),
                                        ("4:5", (22, 27), "4:5", "Instagram hochkant"),
                                        ("21:9", (38, 16), "Kino 21:9", "Breitbild"),
                                        ("3:2", (30, 20), "3:2", "Wie Fotos"),
                                        ("custom", "󰆾", "Eigenes", "Eigenes Seitenverhältnis eingeben")], cols=4,
                             custom=(("Breite", 1, 100, 1, 0), ("Höhe", 1, 100, 1, 0))))
        c = self.card(p, "Auflösung")
        c.append(self.choice("res", [(720, "720p", "HD", "Kurze Seite 720 Pixel"),
                                     (1080, "1080p", "Full HD", "Kurze Seite 1080 Pixel"),
                                     (1440, "1440p", "2K", "Kurze Seite 1440 Pixel"),
                                     (2160, "4K", "Ultra HD", "Kurze Seite 2160 Pixel – Export dauert länger"),
                                     ("custom", "󰆾", "Eigene", "Kurze Seite in Pixeln eingeben")], cols=4,
                             custom=(("Kurze Seite (px)", 144, 4320, 2, 0),)))
        c = self.card(p, "Bildrate")
        c.append(self.choice("fps", [(0, I["video"], "Wie Clip", "Bildrate des ersten Videos"),
                                     (24, "24", "Kino", "24 Bilder/s"), (25, "25", "PAL", "25 Bilder/s"),
                                     (30, "30", "Standard", "30 Bilder/s"), (50, "50", "flüssig", "50 Bilder/s"),
                                     (60, "60", "Gaming", "60 Bilder/s"), (120, "120", "Zeitlupe", "120 Bilder/s"),
                                     ("custom", "󰆾", "Eigene", "Bildrate eingeben, z. B. 29,97")], cols=4,
                             custom=(("Bilder/s", 1, 240, 0.001, 3),)))
        c = self.card(p, "Dynamik")
        c.append(self.choice("hdr", [(False, "SDR", "Standard", "Läuft überall; HDR-Clips werden umgerechnet"),
                                     (True, "HDR", "HLG 10-bit", "Wie die Handy-Kamera: hellere Lichter, mehr Farben. "
                                                                 "MP4 als H.265, nur auf HDR-Bildschirmen voll zu sehen")], cols=2))
        c = self.card(p, "Zwischenbilder")
        c.append(self.choice("interp", [(False, "󰐊", "Wiederholen", "Fehlende Bilder doppeln (schnell)"),
                                        (True, "󰑓", "Berechnen", "Bei höherer Bildrate als im Clip (z. B. 60 aus 30): "
                                         "Bewegung dazwischen berechnen – flüssiger, Export dauert viel länger")], cols=2))
        c = self.card(p, "Bild im Rahmen")
        c.append(self.choice("fill", [(True, I["fill"], "Füllen", "Bild füllt den Rahmen, Ränder werden abgeschnitten"),
                                      (False, I["fitin"], "Einpassen", "Ganzes Bild, schwarze Balken")], cols=2))
        self.fmt_note = self.note("")
        p.append(self.fmt_note)

        # Reiter „Export“
        p = page("export")
        c = fmt_card = self.card(p, "Dateiformat")
        self.fmt_i = 0
        self.fmt_btns = {}
        tiles, group = [], None
        for i, (icon, name, tip) in enumerate(((I["video"], "MP4", "H.264 (HDR: H.265) – läuft überall"),
                                               (I["web"], "WebM", "VP9 – fürs Web"),
                                               (I["gif"], "GIF", "Animiertes Bild, ohne Ton, max. 720 px"),
                                               (I["music"], "MP3", "Nur der Ton"))):
            b = self.tile(icon, name, lambda btn, i=i: btn.get_active() and self._set_fmt(i), tip, toggle=True,
                          active=i == 0, group=group)
            group = group or b
            self.fmt_btns[i] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=4))
        self.audio_btn = self.tile(I["vol"], "Ton behalten", lambda b: None, "Ton mit exportieren", toggle=True, active=True)
        self.hw_btn = self.tile("󰢮", "Grafikkarte", self._hw_toggled,
                                "MP4 auf der Grafikkarte kodieren: deutlich schneller, Dateien etwas größer. "
                                "Das Ergebnis wird geprüft; klappt es nicht, wird automatisch normal exportiert.", toggle=True,
                                active=self.hw_default())
        self.hw_btn.set_sensitive(os.path.exists(VAAPI_DEV))
        c.append(self.grid([self.audio_btn, self.hw_btn], cols=2))
        c = self.card(p, "Dateigröße")
        q_btn = self.tile("󰓎", "Beste Qualität", lambda b: b.get_active() and self.size_card_sync(), "Qualität fest, Größe ergibt sich",
                          toggle=True, active=True)
        self.target_btn = self.tile("󰋊", "Zielgröße", lambda b: self.size_card_sync(),
                                    "Höchstens so viele MB – z. B. für Discord oder Mail (rechnet ohne Grafikkarte, dafür genau)", toggle=True, group=q_btn)
        c.append(self.grid([q_btn, self.target_btn], cols=2))
        self.size_row = Gtk.Box(spacing=6, visible=False)
        self.mb_spin = Gtk.SpinButton.new_with_range(1, 4000, 1)
        self.mb_spin.set_value(10)
        self.mb_spin.add_css_class("pb")
        self.mb_spin.connect("value-changed", lambda *_: self.size_card_sync())
        self.size_row.append(self.mb_spin)
        self.size_row.append(Gtk.Label(label="MB"))
        for mb, tip in ((10, "Discord"), (25, "Mail"), (50, "WhatsApp-Dokument")):
            self.size_row.append(self.button(f"{mb}", lambda mb=mb: self.mb_spin.set_value(mb), tip))
        c.append(self.size_row)
        self.size_note = self.note("")
        self.size_note.set_visible(False)
        c.append(self.size_note)
        c = self.card(p, "Titelbild")
        self.cover_t = None
        self.cover_lbl = self.note("")
        c.append(self.cover_lbl)
        c.append(self.grid([self.tile("󰄀", "Dieses Bild", self.set_cover, "Bild am Abspielkopf wird das Titelbild"),
                            self.tile(I["delete"], "Keins", lambda: self.set_cover(None), "Kein Titelbild")], cols=2))
        self.sync_cover()
        c = exp_card = self.card(p, "Exportieren")
        p.reorder_child_after(c, fmt_card)                # Knopf gleich unter dem Format, Feinheiten darunter
        self.export_sum = Gtk.Label(xalign=0, wrap=True)
        self.export_sum.add_css_class("val")
        c.append(self.export_sum)
        self.export_btn = self.button(I["export"] + "  Exportieren", self.export, "Strg+Umschalt+E", small=False)
        self.export_btn.add_css_class("cut-go")
        c.append(self.export_btn)
        self.q_card = self.card(p, "Warteschlange")
        self.q_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.q_card.append(self.q_box)
        self.q_clear = self.button("󰃢  Fertige entfernen", EXPORTS.clear_done, "Erledigte, abgebrochene und fehlgeschlagene aus der Liste nehmen")
        self.q_card.append(self.q_clear)
        self.q_card.append(self.note("Exporte laufen nacheinander im Hintergrund weiter – auch wenn du weiterschneidest, "
                                     "ein anderes Projekt öffnest oder das Fenster schließt."))
        self._qrows = {}
        p.reorder_child_after(self.q_card, exp_card)
        c.append(self.note("Exakte Schnitte: das Video wird dafür neu kodiert. Die Vorschau nutzt bei 4K/HDR eine "
                           "leichte Kopie, exportiert wird immer aus den Originalen."))

        self.insp_btns["media"].set_active(True)

        # --- Transportleiste: links Werkzeug, Mitte Abspielen + Zeit, rechts Zoom
        bar = Gtk.CenterBox(margin_start=16, margin_end=16)
        bar.add_css_class("cut-bar")
        left = Gtk.Box(spacing=0)
        left.add_css_class("linked")
        self.tool_btns = {}
        group = None
        for key, label, tip in (("drag", I["pointer"], "Verschieben: Stücke ziehen, Kanten ziehen kürzt (V)"),
                                ("cut", I["split"], "Schneiden: Klick auf ein Stück teilt es (C)")):
            b = Gtk.ToggleButton(label=label, tooltip_text=tip, focus_on_click=False, valign=Gtk.Align.CENTER)
            b.add_css_class("pb"); b.add_css_class("seg"); b.add_css_class("cut-icon")
            if group:
                b.set_group(group)
            group = group or b
            b.connect("toggled", lambda btn, key=key: btn.get_active() and self.set_tool(key))
            self.tool_btns[key] = b
            left.append(b)
        self.tool_btns["drag"].set_active(True)
        bar.set_start_widget(left)
        mid = Gtk.Box(spacing=4)
        self.play_btn = self.button(I["play"], self.toggle_play, "Abspielen/Pause (Leertaste)")
        self.play_btn.add_css_class("cut-play")
        for w in (self.button(I["first"], lambda: self.seek(0), "Zum Anfang (Pos1)"),
                  self.button(I["back"], lambda: self.step(-1), "Ein Bild zurück (←, mit Umschalt 1 s)"),
                  self.play_btn,
                  self.button(I["fwd"], lambda: self.step(1), "Ein Bild vor (→, mit Umschalt 1 s)"),
                  self.button(I["last"], lambda: self.seek(self.dur), "Zum Ende (Ende)")):
            w.add_css_class("cut-icon")
            mid.append(w)
        self.time_lbl = Gtk.Label(label="0:00.0 / 0:00.0", width_chars=17, margin_start=10)
        self.time_lbl.add_css_class("big-time")
        mid.append(self.time_lbl)
        bar.set_center_widget(mid)
        right = Gtk.Box(spacing=6)
        self.exp_badge = self.button("", lambda: self.insp_btns["export"].set_active(True), "Exporte laufen – zum Reiter Export")
        self.exp_badge.add_css_class("exp-badge")
        self.exp_badge.set_visible(False)
        right.append(self.exp_badge)
        fs = self.button("󰊓", self.toggle_fullscreen, "Vollbild-Vorschau (Umschalt+F) – bei zwei Bildschirmen auf dem anderen")
        fs.add_css_class("cut-icon")
        right.append(fs)
        self.tall_btn = Gtk.ToggleButton(label=chr(0xF10AC), focus_on_click=False, valign=Gtk.Align.CENTER, active=self.tall,
                                         tooltip_text="Rechte untere Ecke: Werkzeuge bis ganz unten oder Zeitleiste über die ganze Breite (W)")
        self.tall_btn.add_css_class("pb"); self.tall_btn.add_css_class("small"); self.tall_btn.add_css_class("cut-icon")
        self.tall_btn.connect("toggled", lambda b: self.set_tall(b.get_active()))
        right.append(self.tall_btn)
        self.view_btn = Gtk.MenuButton(label=chr(0xF0284), tooltip_text="Größe der Bedienelemente und Spurhöhe (Strg + / − / 0)",
                                       valign=Gtk.Align.CENTER, popover=self.build_view_popover())
        self.view_btn.add_css_class("pb"); self.view_btn.add_css_class("small"); self.view_btn.add_css_class("cut-icon")
        right.append(self.view_btn)
        self.keys_btn = Gtk.MenuButton(label="󰌌", tooltip_text="Tastenkürzel (?)", valign=Gtk.Align.CENTER,
                                       popover=self.keys_popover())
        self.keys_btn.add_css_class("pb"); self.keys_btn.add_css_class("small"); self.keys_btn.add_css_class("cut-icon")
        right.append(self.keys_btn)
        for w in (self.button(I["undo"], self.undo, "Rückgängig (Strg+Z)"),
                  self.button(I["redo"], self.redo, "Wiederholen (Strg+Y)")):
            w.add_css_class("cut-icon")
            right.append(w)
        self.zoom_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -3, math.log2(MAX_ZOOM), 0.05)
        self.zoom_scale.set_draw_value(False)
        self.zoom_scale.set_size_request(120, -1)
        self.zoom_scale.add_css_class("pb")
        self.zoom_scale.set_tooltip_text("Zeitleiste zoomen (Strg+Mausrad, Pinch, +/−; Spurhöhe: Strg+Umschalt+Mausrad)")
        self.zoom_scale.connect("value-changed", lambda s: None if self._zlock else self.set_zoom(
            self.span / self._fit_span() * 2 ** s.get_value()))
        right.append(Gtk.Label(label=I["zoom"]))
        right.append(self.zoom_scale)
        bar.set_end_widget(right)
        self.bar = bar
        self.grid_root.attach(bar, 0, 1, 2, 1)

        handle = Gtk.Box(halign=Gtk.Align.FILL,
                         tooltip_text="Zeitleiste höher/niedriger ziehen (Doppelklick: zurücksetzen)")
        handle.add_css_class("tl-handle")
        grip = Gtk.Separator(halign=Gtk.Align.CENTER, hexpand=True, valign=Gtk.Align.CENTER)
        handle.append(grip)
        handle.set_cursor_from_name("row-resize")
        hd = Gtk.GestureDrag()
        hd.connect("drag-begin", self._resize_begin)
        hd.connect("drag-update", lambda g, dx, dy: self._resize_to(self._tl0 - dy))
        hd.connect("drag-end", self._resize_end)
        handle.add_controller(hd)
        hc = Gtk.GestureClick()
        hc.connect("pressed", lambda g, n, *_: n == 2 and (self._resize_to(180, now=True), self._resize_end()))
        handle.add_controller(hc)
        self.tl_handle = handle
        self.grid_root.attach(handle, 0, 2, 2, 1)
        tl_frame = Gtk.Box(margin_start=16, margin_end=16, margin_bottom=16)
        tl_frame.add_css_class("timeline-frame")
        self.tl_scroll = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                                            hscrollbar_policy=Gtk.PolicyType.AUTOMATIC, hexpand=True,
                                            overlay_scrolling=False)
        self.tl_scroll.set_size_request(-1, self.tl_h)
        self.timeline = Gtk.DrawingArea(content_height=self.tl_h - 14, focusable=True)
        self.timeline.set_draw_func(self.draw_timeline)
        # Abspielkopf auf eigener Ebene: beim Abspielen wird nur er neu gezeichnet, nicht die ganze Zeitleiste
        self.ph_layer = Gtk.DrawingArea(can_target=False)
        self.ph_layer.set_draw_func(self.draw_playhead)
        tl_ov = Gtk.Overlay(child=self.timeline)
        tl_ov.add_overlay(self.ph_layer)
        self.tl_scroll.set_child(tl_ov)
        self.tl_scroll.get_child().set_scroll_to_focus(False)   # sonst springt die Ansicht bei jedem Klick/Menü an den Anfang
        self.tl_scroll.get_hadjustment().connect("changed", lambda *_: self.resize_timeline())
        for adj in (self.tl_scroll.get_hadjustment(), self.tl_scroll.get_vadjustment()):    # nur der sichtbare Teil wird gezeichnet
            adj.connect("value-changed", lambda *_: (self.timeline.queue_draw(), self.ph_layer.queue_draw()))
        self.heads = Gtk.DrawingArea(content_width=HEAD_W, has_tooltip=True)
        self.heads.set_draw_func(self.draw_heads)
        self.heads.connect("query-tooltip", self.head_tooltip)
        hclick = Gtk.GestureClick()
        hclick.connect("pressed", lambda g, n, x, y: (lambda hit: hit and self.toggle_flag(*hit))(self.head_at(x, y)))
        self.heads.add_controller(hclick)
        self.timeline.connect("resize", lambda *_: self.heads.queue_draw())
        self.tl_scroll.get_vadjustment().connect("value-changed", lambda *_: self.heads.queue_draw())
        tl_frame.append(self.heads)
        tl_frame.append(self.tl_scroll)
        self.tl_frame = tl_frame
        self.grid_root.attach(tl_frame, 0, 3, 2, 1)

        drag = Gtk.GestureDrag()
        self._shift_click = False
        drag.connect("drag-begin", lambda g, x, y: (setattr(self, "_shift_click", bool(
            g.get_current_event_state() & Gdk.ModifierType.SHIFT_MASK)), self.on_drag_begin(g, x, y)))
        drag.connect("drag-update", self.on_drag_update)
        drag.connect("drag-end", self.on_drag_end)
        self.timeline.add_controller(drag)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self.on_motion)
        motion.connect("leave", lambda *_: (setattr(self, "_hover_x", None), setattr(self, "_hover_snap", None),
                                            setattr(self, "_hover_edge", None), self.timeline.queue_draw()))
        self.timeline.add_controller(motion)
        ctx = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
        ctx.connect("pressed", self.on_context)
        self.timeline.add_controller(ctx)
        zoom = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES)
        zoom.connect("scroll", self.on_scroll)
        self.timeline.add_controller(zoom)
        pinch = Gtk.GestureZoom()                     # Trackpad: Pinch zoomt an der Fingerposition
        pinch.connect("begin", lambda g, s: setattr(self, "_pv0", self.span / self.zoom))
        pinch.connect("scale-changed", self.on_pinch)
        self.timeline.add_controller(pinch)
        pan = Gtk.GestureDrag(button=Gdk.BUTTON_MIDDLE)   # Mittlere Taste ziehen = Zeitleiste verschieben
        pan.connect("drag-begin", lambda g, x, y: setattr(self, "_pan0", (self.tl_scroll.get_hadjustment().get_value(),
                                                                        self.tl_scroll.get_vadjustment().get_value())))
        pan.connect("drag-update", self.on_pan)
        self.tl_scroll.add_controller(pan)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)       # Leertaste soll immer abspielen/stoppen
        keys.connect("key-pressed", self.on_key)
        keys.connect("key-released", lambda c, kv, *_: (Gdk.keyval_name(kv) or "").lower() == "k" and setattr(self, "_k_down", False))
        self.add_controller(keys)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self.on_drop)
        self.add_controller(drop)
        self.apply_project()
        self.refresh_clips()
        self.refresh_history()
        self.set_tall(self.tall)
        self.set_ui_scale(self.ui_k)

    def build_empty(self):
        """Startbild eines leeren Projekts: Medien holen, Format wählen, frühere Projekte."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, halign=Gtk.Align.CENTER)
        box.add_css_class("cut-empty")
        t = Gtk.Label(label="Neues Projekt")
        t.add_css_class("cut-empty-title")
        box.append(t)
        self.empty_sub = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=40)
        self.empty_sub.add_css_class("note")
        box.append(self.empty_sub)
        row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3, min_children_per_line=1,
                          column_spacing=10, row_spacing=10, homogeneous=True)
        row.set_max_children_per_line(4)
        for icon, name, cb, tip in ((I["add"], "Medien hinzufügen", self.pick_add, "Videos oder Musik wählen – oder hierher ziehen"),
                                    (I["aspect"], "Format wählen", lambda: self.insp_btns["format"].set_active(True),
                                     "Hochkant, quer, Bildrate, HDR"),
                                    (I["folder"], "Projekt öffnen", self.pick_project, "Gespeichertes .scourge-Projekt weiterbearbeiten"),
                                    (I["youtube"], "Von YouTube", self.focus_yt, "Link unter „Medien“ einfügen")):
            b = self.tile(icon, name, cb, tip)
            b.add_css_class("big")
            row.append(b)
        box.append(row)
        self.recent_head = Gtk.Label(label="Zuletzt bearbeitet", xalign=0, margin_top=8)
        self.recent_head.add_css_class("card-title")
        box.append(self.recent_head)
        self.recent_grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                                       min_children_per_line=1, column_spacing=8, row_spacing=8, homogeneous=True)
        box.append(self.recent_grid)
        hint = Gtk.Label(label="Tipp: Dateien einfach ins Fenster ziehen", wrap=True)
        hint.add_css_class("note")
        box.append(hint)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                valign=Gtk.Align.CENTER, margin_start=12, margin_end=12)
        sc.set_child(box)
        return sc

    def focus_yt(self):
        self.insp_btns["media"].set_active(True)
        self.yt_entry.grab_focus()

    def tile(self, icon, name, cb, tip=None, toggle=False, active=False, group=None):
        """Kachel: großes Symbol über kurzem Namen (wie in Apple-Apps). toggle → cb(button) bei Umschalten."""
        b = Gtk.ToggleButton(active=active) if toggle else Gtk.Button()
        b.add_css_class("cut-tile")
        b.set_focus_on_click(False)
        if tip:
            b.set_tooltip_text(tip)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        if isinstance(icon, tuple):                   # Seitenverhältnis als kleines Rechteck
            fr = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
            fr.set_size_request(*icon)
            fr.add_css_class("ar-glyph")
            holder = Gtk.Box(halign=Gtk.Align.CENTER, height_request=30)
            holder.append(fr)
            box.append(holder)
        else:
            il = Gtk.Label(label=icon or I["video"])
            il.add_css_class("tile-icon")
            box.append(il)
        nl = Gtk.Label(label=name, ellipsize=3, max_width_chars=12)
        nl.add_css_class("tile-name")
        box.append(nl)
        b.set_child(box)
        if toggle:
            if group:
                b.set_group(group)
            b.connect("toggled", cb)
        else:
            b.connect("clicked", lambda *_: cb())
        return b

    def grid(self, widgets, cols=3):
        g = Gtk.Grid(column_homogeneous=True, row_spacing=6, column_spacing=6)
        for i, w in enumerate(widgets):
            g.attach(w, i % cols, i // cols, 1, 1)
        for i in range(len(widgets), cols):            # gleiche Kachelbreite, auch wenn die Reihe nicht voll ist
            g.attach(Gtk.Box(), i, 0, 1, 1)
        return g

    def choice(self, key, options, cols=3, custom=None):
        """Kachelgruppe für eine Projekteinstellung: genau eine ist an. custom = Eingabefelder für „Eigene“
        ((Name, min, max, Schritt, Nachkommastellen), …); die Kachel mit val "custom" zeigt sie."""
        tiles, group = [], None
        for val, icon, name, tip in options:
            if val == "custom":
                cb = lambda btn, key=key: self._custom_toggled(key, btn.get_active())
            else:
                cb = lambda btn, val=val: btn.get_active() and self.set_proj(key, val)
            b = self.tile(icon, name, cb, tip, toggle=True, active=self.proj[key] == val, group=group)
            group = group or b
            self.proj_btns[(key, val)] = b
            tiles.append(b)
        g = self.grid(tiles, cols)
        if not custom:
            return g
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.append(g)
        row = Gtk.Box(spacing=8, visible=False)
        spins = []
        for i, (label, lo, hi, step, digits) in enumerate(custom):
            if i:
                row.append(Gtk.Label(label=":"))
            l = Gtk.Label(label=label)
            l.add_css_class("note")
            row.append(l)
            sp = Gtk.SpinButton.new_with_range(lo, hi, step)
            sp.set_digits(digits)
            sp.add_css_class("pb")
            sp.connect("value-changed", lambda *_, key=key: self._custom_changed(key))
            row.append(sp)
            spins.append(sp)
        box.append(row)
        self.custom_rows[key] = (row, spins)
        return box

    def _custom_value(self, key):
        row, sp = self.custom_rows[key]
        if key == "aspect":
            return f"{int(sp[0].get_value())}:{int(sp[1].get_value())}"
        if key == "res":
            return int(sp[0].get_value()) // 2 * 2
        v = round(sp[0].get_value(), 3)
        return int(v) if v == int(v) else v

    def _custom_fill(self, key):
        """Eingabefelder mit dem aktuellen Wert (oder einem sinnvollen Start) füllen, ohne etwas auszulösen."""
        row, sp = self.custom_rows[key]
        v = self.proj[key]
        self._clock = True
        if key == "aspect":
            a, b = (v.split(":") if isinstance(v, str) and ":" in v else ("16", "9"))
            sp[0].set_value(int(a)); sp[1].set_value(int(b))
        elif key == "res":
            sp[0].set_value(v or 1080)
        else:
            sp[0].set_value(v or self.out_fps())
        self._clock = False

    def _custom_toggled(self, key, on):
        row, _sp = self.custom_rows[key]
        row.set_visible(on)
        if on and not getattr(self, "_applying", False):
            self._custom_fill(key)
            self.set_proj(key, self._custom_value(key))

    def _custom_changed(self, key):
        if not getattr(self, "_clock", False):
            self.set_proj(key, self._custom_value(key))

    # ================= Projektformat =================
    def first_video(self):
        return next((c for c in self.sources if c["has_video"] and not c.get("img")), None)

    def out_size(self):
        """Ausgabegröße aus Seitenverhältnis und Auflösung (kurze Seite = Auflösung, gerade Zahlen)."""
        v = self.first_video()
        short = self.proj["res"]
        if self.proj["aspect"] == "orig":
            ok = bool(v and v["w"] and v["h"])
            ratio = v["w"] / v["h"] if ok else 16 / 9
            if ok:
                short = min(short, v["w"], v["h"])        # „Wie Clip“ vergrößert nie
        else:
            a, b = self.proj["aspect"].split(":")
            ratio = int(a) / int(b)

        def even(x):
            return max(2, int(round(x / 2)) * 2)
        return (even(short * ratio), even(short)) if ratio >= 1 else (even(short), even(short / ratio))

    def out_fps(self):
        if self.proj["fps"]:
            return float(self.proj["fps"])
        # Handyvideos haben schwankende Bildraten (30.049 …): auf die glatte Zahl runden
        return float(round(self.fps)) if abs(self.fps - round(self.fps)) < 0.1 else self.fps

    def preset_of(self, key):
        return next((p for p in PRESETS if p[0] == key), None)

    def set_preset(self, key):
        if getattr(self, "_applying", False):
            return
        pr = self.preset_of(key)
        self.proj |= pr[3] | {"hdr": False, "fill": True, "preset": key}
        self.set_proj("preset", key, force=True)

    def set_proj(self, key, val, force=False):
        if not force and self.proj.get(key) == val and type(self.proj.get(key)) is type(val):
            return
        self.proj[key] = val
        pr = self.preset_of(self.proj.get("preset"))
        if pr and any(self.proj.get(k) != v for k, v in (pr[3] | {"hdr": False}).items()):
            self.proj["preset"] = None                     # Vorlage verändert → keine Vorlage mehr
        try:
            import settings_menu
            settings_menu.put("cutter_project", self.proj)     # nächstes neues Projekt startet genauso
        except Exception:
            pass
        if self.items:
            self.mark_dirty(undoable=False)
        self.apply_project()

    def apply_project(self):
        if hasattr(self, "text_card") and any(i.get("txt") for i in self.items):
            self.sync_text_sources()                  # Texte immer in Projektgröße
        """Vorschau-Rahmen, Kacheln und Zusammenfassung an die Projekteinstellungen anpassen."""
        W, H = self.out_size()
        self.aspect.set_ratio(W / H)
        self.picture.set_content_fit(Gtk.ContentFit.COVER if self.proj["fill"] else Gtk.ContentFit.CONTAIN)
        if self.fs:
            self.fs.sync()
        self._applying = True
        for (k, v), b in self.proj_btns.items():
            if self.proj[k] == v and type(self.proj[k]) is type(v) and not b.get_active():
                b.set_active(True)
        for k in self.custom_rows:                         # Wert passt zu keiner Kachel → „Eigene“
            if not any(self.proj[k] == v and type(self.proj[k]) is type(v) for (kk, v) in self.proj_btns if kk == k):
                if not self.proj_btns[(k, "custom")].get_active():      # beim Tippen nicht dazwischenfunken
                    self._custom_fill(k)
                self.proj_btns[(k, "custom")].set_active(True)
                self.custom_rows[k][0].set_visible(True)
        pk = self.proj.get("preset")
        (self.preset_btns[pk] if pk in self.preset_btns else self._preset_none).set_active(True)
        self._applying = False
        fps = f"{self.out_fps():.3f}".rstrip("0").rstrip(".")
        hdr = self.proj["hdr"]
        line = f"{W}×{H} · {fps} fps · " + ("HDR (HLG 10-bit)" if hdr else "SDR")
        notes = ["Ausgabe: " + line + (" · Vorschau zeigt HDR-Clips als SDR" if hdr else "")]
        src_fps = max([c.get("fps", 0) for c in self.sources if c["has_video"]] + [0])
        if src_fps and self.out_fps() > src_fps + 0.5:
            notes.append(f"Die Clips haben nur {src_fps:.0f} Bilder/s – " +
                         ("die fehlenden Bilder werden beim Export flüssig berechnet (dauert deutlich länger)."
                          if self.proj.get("interp") else
                          "fehlende Bilder werden wiederholt. „Zwischenbilder“ rechnet sie flüssig."))
        pr = self.preset_of(pk)
        if pr and pr[4] and self.dur > pr[4]:
            notes.append(f"⚠ {pr[1]} erlaubt höchstens {fmt(pr[4], False)} – dein Schnitt ist {fmt(self.dur, False)} lang.")
        if pr and hdr:
            notes.append("Für Instagram/TikTok besser SDR: HDR wird dort oft falsch angezeigt.")
        self.fmt_note.set_label("\n".join(notes))
        self.empty_sub.set_label(line + " – unter „Format“ änderbar")
        i = self.fmt_i
        hw = " · Grafikkarte" if self.use_hw() else ""
        self.export_sum.set_label(["MP4 · " + line + (" · H.265" if hdr else " · H.264") + hw,
                                   f"WebM · {W}×{H} · {fps} fps · SDR", "GIF · max. 720 px · 15 fps · ohne Ton",
                                   "MP3 · nur Ton"][i])
        self.audio_btn.set_sensitive(self.has_audio and i != 2)
        if hasattr(self, "size_row"):
            self.size_card_sync()

    def _set_fmt(self, i):
        self.fmt_i = i
        self.apply_project()

    def new_project(self):
        self.tab.open_cutter(None)

    # ================= Mediathek / letzte Projekte =================
    def media_tile(self, si, c):
        b = Gtk.Button(tooltip_text=c["path"])
        b.add_css_class("cut-tile")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        ov = Gtk.Overlay()
        if c.get("poster"):
            pic = Gtk.Picture(paintable=c["poster"], content_fit=Gtk.ContentFit.COVER, height_request=62,
                              overflow=Gtk.Overflow.HIDDEN)
            pic.add_css_class("cut-canvas")
            ov.set_child(pic)
        else:
            il = Gtk.Label(label=I["video"] if c["has_video"] else I["music"], height_request=62)
            il.add_css_class("tile-icon")
            ov.set_child(il)
        uses = sum(1 for i in self.items if i["src"] == si)
        b.add_css_class("used" if uses else "unused")
        mark = Gtk.Label(label=f"󰄬 {uses}×" if uses else "0×", halign=Gtk.Align.START,
                         valign=Gtk.Align.START, margin_start=3, margin_top=3,
                         tooltip_text=f"{uses}× in der Zeitleiste" if uses else "Nicht in der Zeitleiste")
        mark.add_css_class("cut-used" if uses else "cut-unused")
        ov.add_overlay(mark)
        b.set_tooltip_text(c["path"] + ("\nKlick: zum ersten Stück springen" if uses else "\nKlick: hinten in die Zeitleiste legen"))
        badge = Gtk.Label(label=("Sticker" if c.get("alpha") else "Bild") if c.get("img") else
                          ("HDR · " if c.get("hdr") else "") + fmt(c["dur"], False),
                          halign=Gtk.Align.END, valign=Gtk.Align.END, margin_end=3, margin_bottom=3)
        badge.add_css_class("cut-badge")
        ov.add_overlay(badge)
        if len(self.sources) > 1:
            x = self.button("󰅖", lambda: self.remove_source(si), "Clip samt allen Stücken entfernen")
            x.set_halign(Gtk.Align.END); x.set_valign(Gtk.Align.START)
            ov.add_overlay(x)
        box.append(ov)
        name = Gtk.Label(label=os.path.basename(c["path"]), ellipsize=3, max_width_chars=10)
        name.add_css_class("tile-name")
        box.append(name)
        if "proxy" in c:
            sub = Gtk.Label(label=f"Vorschau {int(c['proxy'] * 100)} %")
            sub.add_css_class("tile-sub")
            box.append(sub)
        b.set_child(box)

        def go():
            it = min((i for i in self.items if i["src"] == si), key=lambda i: i["pos"], default=None)
            if not it:                                   # noch nicht verwendet → anlegen
                self.save_undo("Clip ablegen")
                it = self.place_source(si)
                self.mark_dirty()
                self.after_edit()
            self.select(it)
            self.seek(it["pos"])
        b.connect("clicked", lambda *_: go())
        return b

    def drafts(self):
        out = []
        try:
            names = os.listdir(DRAFTS)
        except OSError:
            return out
        for n in names:
            if not n.endswith(".json") or n == "index.json":
                continue
            f = os.path.join(DRAFTS, n)
            try:
                d = json.load(open(f))
            except (OSError, ValueError):
                continue
            if d.get("sources"):
                out.append((d.get("saved", 0), f, d))
        return sorted(out, key=lambda x: x[0], reverse=True)[:6]

    def refresh_recent(self):
        while (w := self.recent_grid.get_first_child()):
            self.recent_grid.remove(w)
        ds = self.drafts()
        projects = self.recent_projects()
        self.recent_head.set_visible(bool(ds or projects))
        for p in projects[:6]:
            self.recent_grid.append(self.tile(I["save"], os.path.splitext(os.path.basename(p))[0],
                                              lambda p=p: self.tab.open_cutter(p), "Projekt: " + p))
        for saved, f, d in ds:
            name = os.path.splitext(os.path.basename(d["sources"][0]))[0]
            n = len(d["sources"])
            b = self.tile(I["film"], name, lambda f=f: self.load_draft(f),
                          f"{time.strftime('%d.%m. %H:%M', time.localtime(saved))} · {n} Clip{'s' if n > 1 else ''}")
            self.recent_grid.append(b)

    # ================= Vorschau-Kopien (Proxy) =================
    def setup_play(self, c, token):
        """Was die Vorschau abspielt: Musik als Opus, schwere Videos (4K, HDR, 10-bit) als leichte 720p-Kopie."""
        if c.get("img"):
            return
        if not c["has_video"]:
            player.playable(c["path"], "audio", lambda out, c=c: self._playable(c, out))
            return
        if not needs_proxy(c):
            c["play"] = c["path"]
            return
        out = proxy_path(c["path"])
        if os.path.exists(out):
            c["play"] = out
            return
        c["play"], c["proxy"] = None, 0.0
        threading.Thread(target=self.make_proxy, args=(c, out), daemon=True).start()

    def make_proxy(self, c, out):
        with _PROXY_LOCK:                                  # eine Kopie nach der anderen, jede nutzt alle Kerne
            if os.path.exists(out):
                ok = True
            else:
                os.makedirs(PROXY_DIR, exist_ok=True)
                prune_proxies()
                tmp = out + ".part.mp4"
                S = PROXY_SHORT
                vf = (f"scale=w='if(gt(iw,ih),-2,min({S},iw))':h='if(gt(iw,ih),min({S},ih),-2)'"
                      + ("," + TONEMAP if c.get("hdr") else "") + ",format=yuv420p")
                cmd = ["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-i", c["path"],
                       "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast",
                       "-crf", "23", "-g", "15", "-c:a", "aac", "-b:a", "128k", tmp]
                ok = False
                try:
                    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                    for line in p.stdout:
                        if line.startswith("out_time_us=") and c["dur"]:
                            try:
                                c["proxy"] = min(0.99, int(line.split("=")[1]) / 1e6 / c["dur"])
                            except ValueError:
                                continue
                            GLib.idle_add(self.proxy_progress)
                    ok = p.wait() == 0
                    if ok:
                        os.replace(tmp, out)
                except OSError:
                    pass
                if not ok and os.path.exists(tmp):
                    os.unlink(tmp)
        GLib.idle_add(self.proxy_done, c, out if ok else c["path"])

    def proxy_progress(self):
        busy = [c for c in self.sources if "proxy" in c]
        if busy:
            pct = int(sum(c["proxy"] for c in busy) / len(busy) * 100)
            self.proxy_lbl.set_label(f"Vorschau wird vorbereitet … {pct} %")
        self.proxy_lbl.set_visible(bool(busy))
        now = time.monotonic()
        if now - getattr(self, "_proxy_t", 0) > 1.0:        # Mediathek nicht bei jeder Zeile neu bauen
            self._proxy_t = now
            self.refresh_clips()
        return False

    def proxy_done(self, c, play):
        c.pop("proxy", None)
        c["play"] = play
        if c in self.sources:
            self.cur_src = None
            self.sync_players(self.playhead, force=True)
            self.refresh_clips()
        self.proxy_progress()
        return False

    def card(self, parent, title):
        box = ch.Card(title, spacing=8)
        parent.append(box)
        return box

    def note(self, text):
        l = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=34)
        l.add_css_class("note")
        return l

    def button(self, label, cb, tip=None, small=True):
        b = Gtk.Button(label=label, tooltip_text=tip, valign=Gtk.Align.CENTER)
        b.add_css_class("pb")
        if small:
            b.add_css_class("small")
        b.connect("clicked", lambda *_: cb())
        return b

    def toggle(self, label, active, tip, cb):
        b = Gtk.ToggleButton(label=label, active=active, valign=Gtk.Align.CENTER, focus_on_click=False, tooltip_text=tip)
        b.add_css_class("pb"); b.add_css_class("small")
        b.connect("toggled", cb)
        return b

    # ================= Clip: Position, Größe, Drehung, Deckkraft, Zuschnitt =================
    TF_SLIDERS = (("x", "Links/rechts", -100, 100, 1, "{:+.0f} %", 100), ("y", "Oben/unten", -100, 100, 1, "{:+.0f} %", 100),
                  ("scale", "Größe", 5, 400, 1, "{:.0f} %", 100), ("rot", "Drehung", -180, 180, 1, "{:+.0f}°", 1),
                  ("op", "Deckkraft", 0, 100, 1, "{:.0f} %", 100))
    TF_CROP = (("cl", "Links"), ("ct", "Oben"), ("cr", "Rechts"), ("cb", "Unten"))
    TF_LABEL = {"x": "Position", "y": "Position", "scale": "Größe", "rot": "Drehung", "op": "Deckkraft",
                "cl": "Zuschnitt", "ct": "Zuschnitt", "cr": "Zuschnitt", "cb": "Zuschnitt", "fit": "Einpassen",
                "flip": "Spiegeln"}

    def build_clip_tab(self, p):
        self.build_text_card(p)
        self.build_shape_card(p)
        c = self.card(p, "Ebene")
        self.tf_lbl = self.note("")
        c.append(self.tf_lbl)
        self.tf_grid = self.grid([
            self.tile("󰊓", "Vollbild", lambda: self.tf_apply({}, "Vollbild"), "Alles zurücksetzen: füllt wieder das Bild"),
            self.tile("󰁛", "Oben links", lambda: self.pip(-1, -1), "Bild-im-Bild oben links"),
            self.tile("󰁜", "Oben rechts", lambda: self.pip(1, -1), "Bild-im-Bild oben rechts"),
            self.tile("󰁃", "Unten links", lambda: self.pip(-1, 1), "Bild-im-Bild unten links"),
            self.tile("󰁂", "Unten rechts", lambda: self.pip(1, 1), "Bild-im-Bild unten rechts"),
            self.tile("󰯌", "Spiegeln", lambda: self.set_tf("flip", not tf_of(self.sel)["flip"]) if self.sel else None,
                      "Links und rechts tauschen")])
        c.append(self.tf_grid)
        c.append(self.note("In der Vorschau ziehen verschiebt das markierte Stück, Strg+Mausrad ändert die Größe. "
                           "Bild-im-Bild: das kleine Video muss auf einer höheren Spur liegen als das große "
                           "(V1 ist ganz unten; das kleine mit Alt+↑ höher legen)."))
        c = self.card(p, "Anpassen")
        self.tf_scales = {}
        self.kf_btns = {}
        self.tf_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for key, label, lo, hi, step, form, mul in self.TF_SLIDERS:
            self.tf_box.append(self._tf_slider(key, label, lo, hi, step, form, mul))
        c.append(self.tf_box)
        c = self.card(p, "Animation")
        self.kf_lbl = self.note("")
        c.append(self.kf_lbl)
        self.kf_grid = self.grid([
            self.tile("󰒮", "Voriger", lambda: self.jump_kf(-1), "Zum vorigen Keyframe (Strg+←)"),
            self.tile("󰒭", "Nächster", lambda: self.jump_kf(1), "Zum nächsten Keyframe (Strg+→)"),
            self.tile("󰛦", "Ranzoomen", self.ken_burns, "Langsam ranzoomen über das ganze Stück (100 → 115 %) – gut für Fotos"),
            self.tile(I["delete"], "Entfernen", self.clear_anim, "Alle Keyframes des Stücks entfernen, der Wert an dieser Stelle bleibt")],
            cols=4)
        c.append(self.kf_grid)
        self.build_mask_card(p)
        self.build_fx_card(p)
        self.build_trans_card(p)
        self.build_tempo_card(p)
        p.reorder_child_after(self.text_card, None)
        c = self.card(p, "Zuschneiden")
        self.crop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for key, label in self.TF_CROP:
            self.crop_box.append(self._tf_slider(key, label, 0, 45, 1, "{:.0f} %", 100))
        c.append(self.crop_box)
        c = self.card(p, "Im Rahmen")
        self.fit_btns = {}
        tiles, group = [], None
        for val, icon, name, tip in (("proj", I["aspect"], "Wie Projekt", "Wie unter „Format“ eingestellt"),
                                     ("fill", I["fill"], "Füllen", "Füllt den Rahmen, Ränder werden abgeschnitten"),
                                     ("fit", I["fitin"], "Einpassen", "Ganzes Bild sichtbar")):
            b = self.tile(icon, name, lambda btn, val=val: btn.get_active() and not self._tflock and self.set_tf("fit", val),
                          tip, toggle=True, active=val == "proj", group=group)
            group = group or b
            self.fit_btns[val] = b
            tiles.append(b)
        c.append(self.grid(tiles))
        self._tflock = False
        self._tf_undo = None
        self._tf_timer = None
        self.sync_tf_ui()

    # ================= Ton: sauber, gleich laut, Ducking, Beats, Musik aus musicalist =================
    def build_ton_tab(self, p):
        self.build_subs_card(p)
        self._tonlock = False
        c = self.card(p, "Stück")
        self.ton_lbl = self.note("")
        c.append(self.ton_lbl)
        nl = Gtk.Label(label="Rauschen entfernen", xalign=0)
        nl.add_css_class("keys-title")
        c.append(nl)
        tiles, group = [], None
        self.nr_btns = {}
        for val, icon, name, tip in ((0, "󰜺", "Aus", "Ton unverändert"),
                                     (1, "󰕾", "Leicht", "Gleichmäßiges Rauschen leiser (Lüfter, Raum)"),
                                     (2, "󰖁", "Stark", "Kräftig entrauschen – für sehr verrauschte Aufnahmen")):
            b = self.tile(icon, name, lambda btn, val=val: btn.get_active() and self.set_ton("nr", val), tip, toggle=True,
                          active=val == 0, group=group)
            group = group or b
            self.nr_btns[val] = b
            tiles.append(b)
        self.wind_btn = self.tile("󰖝", "Wind & Brummen", lambda b: self.set_ton("wind", b.get_active()),
                                  "Tiefe Töne unter 100 Hz und Netzbrummen (50/100 Hz) weg – gegen Windgeräusche", toggle=True)
        self.nr_grid = self.grid(tiles + [self.wind_btn], cols=4)
        c.append(self.nr_grid)
        self.probe_btn = self.button("󰐊  Probehören (5 s)", self.probe_listen,
                                     "Die nächsten 5 Sekunden ab dem Abspielkopf mit Filter anhören", small=False)
        c.append(self.probe_btn)
        bl = Gtk.Label(label="Beats", xalign=0)
        bl.add_css_class("keys-title")
        c.append(bl)
        self.beat_lbl = self.note("")
        c.append(self.beat_lbl)
        self.beat_grid = self.grid([
            self.tile("󰎈", "Erkennen", self.detect_beats, "Beats der Musik finden: Stücke rasten daran ein"),
            self.tile("󰄾", "Jeder Beat", lambda: self.cut_on_beats(1), "Markiertes Video an jedem Beat schneiden"),
            self.tile("󰄿", "Jeder 2.", lambda: self.cut_on_beats(2), "An jedem zweiten Beat schneiden"),
            self.tile("󰅀", "Jeder 4.", lambda: self.cut_on_beats(4), "An jedem vierten Beat schneiden (ein Takt)")], cols=4)
        c.append(self.beat_grid)
        c = self.card(p, "Ganzes Projekt")
        self.level_btn = self.tile("󰓃", "Gleich laut", lambda b: self.set_proj("level", b.get_active()),
                                   "Jedes Stück auf dieselbe Lautheit bringen (leise Clips lauter, laute leiser)",
                                   toggle=True, active=self.proj.get("level", False))
        c.append(self.grid([self.level_btn], cols=1))
        ll = Gtk.Label(label="Lautheit beim Export", xalign=0)
        ll.add_css_class("keys-title")
        c.append(ll)
        c.append(self.choice("loud", [("off", "󰜺", "Aus", "Lautstärke wie geschnitten"),
                                      ("social", "󰕾", "Social", "−14 LUFS wie Instagram, TikTok, YouTube"),
                                      ("calm", "󰖀", "Ruhig", "−16 LUFS, etwas leiser (Podcasts, Apple)"),
                                      ("film", "󰎁", "Film", "−23 LUFS, viel Luft für laute Stellen (TV, Kino)")], cols=4))
        dl = Gtk.Label(label="Musik unter Sprache leiser (Ducking)", xalign=0)
        dl.add_css_class("keys-title")
        c.append(dl)
        c.append(self.choice("duck", [(v, ("󰜺", "󰖀", "󰕿")[v], n, t) for v, n, t in (
            (0, "Aus", "Musik bleibt gleich laut"),
            (1, "Leicht", "Musik geht etwas zurück, sobald im Video gesprochen wird"),
            (2, "Stark", "Musik tritt deutlich zurück, Stimme steht vorn"))], cols=3))
        c.append(self.note("Musik = Stücke ohne Bild (MP3 u. ä.), Sprache = Ton der Videos. Die Vorschau zeigt Ducking und "
                           "„gleich laut“ ungefähr (sie kann nur leiser, nicht lauter); der Export macht es genau."))
        c = self.card(p, "Musik aus musicalist")
        self.mu_entry = Gtk.SearchEntry(placeholder_text="Titel oder Interpret …", hexpand=True)
        self.mu_entry.add_css_class("pb")
        self.mu_entry.connect("search-changed", lambda *_: self.refresh_musicalist())
        c.append(self.mu_entry)
        self.mu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        c.append(self.mu_box)
        self.mu_card = c
        self.refresh_musicalist()
        self.sync_ton_ui()

    # ================= Untertitel =================
    def build_subs_card(self, p):
        c = self.card(p, "Untertitel")
        self._sublock = False
        self.sub_lbl = self.note("")
        c.append(self.sub_lbl)
        row = Gtk.Box(spacing=6)
        self.sub_lang = Gtk.DropDown(model=Gtk.StringList.new(["Sprache erkennen", "Deutsch", "Englisch"]), hexpand=True)
        self.sub_lang.add_css_class("pb")
        row.append(self.sub_lang)
        self.sub_go = self.button("󰗊  Erstellen", self.make_subs, "Gesprochenes in den Videos erkennen und als Untertitel anlegen "
                                  "(Musik wird ignoriert)", small=False)
        self.sub_go.add_css_class("cut-go")
        row.append(self.sub_go)
        c.append(row)
        self.sub_bar = Gtk.ProgressBar(visible=False)
        self.sub_bar.add_css_class("pb")
        c.append(self.sub_bar)
        tiles, group = [], None
        self.sub_style_btns = {}
        for key, (name, _st) in SUB_STYLES.items():
            b = self.tile({"words": "󰊄", "classic": "󰨖", "box": "󰆟", "cinema": "󰿎"}[key], name,
                          lambda btn, key=key: btn.get_active() and self.set_sub("style", key, "Untertitel-Stil"),
                          {"words": "Reels-Stil: kurze Häppchen, GROSS, das gesprochene Wort leuchtet gelb",
                           "classic": "Weiß mit Kontur, unten – wie im Fernsehen",
                           "box": "Weiß auf halbdurchsichtigem Kasten – auf jedem Bild lesbar",
                           "cinema": "Feine Serifenschrift, leicht gesperrt – wie im Kino"}[key],
                          toggle=True, active=key == "classic", group=group)
            group = group or b
            self.sub_style_btns[key] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=4))
        tiles, group = [], None
        self.sub_pos_btns = {}
        for key, (name, _a, _m) in SUB_POS.items():
            b = self.tile({"bottom": "󰁅", "lower": "󰘣", "mid": "󰘢", "top": "󰁝"}[key], name,
                          lambda btn, key=key: btn.get_active() and self.set_sub("pos", key, "Untertitel-Lage"),
                          f"Untertitel {name.lower()}", toggle=True, group=group)
            group = group or b
            self.sub_pos_btns[key] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=4))
        srow = Gtk.Box(spacing=8)
        sl = Gtk.Label(label="Größe", xalign=0, width_chars=11)
        sl.add_css_class("note")
        self.sub_size = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 60, 160, 5)
        self.sub_size.set_value(100); self.sub_size.set_hexpand(True); self.sub_size.add_css_class("pb")
        self.sub_size.set_format_value_func(lambda sc, v: f"{v:.0f} %")
        self.sub_size.connect("value-changed", lambda sc: self.set_sub("size", round(sc.get_value() / 100, 2), "Untertitel-Größe"))
        srow.append(sl); srow.append(self.sub_size)
        c.append(srow)
        self.sub_tools = self.grid([
            self.tile("󰈈", "Zeigen", lambda b: self.set_sub("on", b.get_active(), "Untertitel an/aus"),
                      "Untertitel in Vorschau und Export zeigen", toggle=True, active=True),
            self.tile("󰑐", "Neu aufteilen", self.rechunk_subs, "Zeilen für den gewählten Stil neu bilden (eigene Textänderungen gehen verloren)"),
            self.tile(I["delete"], "Alle löschen", self.clear_subs, "Alle Untertitel entfernen")], cols=3)
        self.sub_on_btn = self.sub_tools.get_child_at(0, 0)
        c.append(self.sub_tools)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True, max_content_height=320)
        self.sub_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        sc.set_child(self.sub_list)
        c.append(sc)
        self._sub_edit_timer = None
        self.refresh_subs()

    def set_sub(self, key, val, label):
        if self._sublock or self.subs.get(key) == val:
            return
        if self._tf_undo != ("subs", key):
            self.save_undo(label)
            self._tf_undo = ("subs", key)
        if self._tf_timer:
            GLib.source_remove(self._tf_timer)
        self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        self.subs = {**self.subs, key: val}
        self.dirty = True
        self.refresh_subs(list_too=key in ("style",))

    def refresh_subs(self, list_too=True):
        """Bedienelemente, Liste und Vorschau an self.subs anpassen."""
        if not hasattr(self, "sub_list"):
            return
        sb = self.subs
        st = SUB_STYLES[sb.get("style", "classic")][1]
        self._sublock = True
        self.sub_style_btns[sb.get("style", "classic")].set_active(True)
        self.sub_pos_btns[sb.get("pos") or st["pos"]].set_active(True)
        self.sub_size.set_value(sb.get("size", 1.0) * 100)
        self.sub_on_btn.set_active(sb.get("on", True))
        self._sublock = False
        n = len(sb.get("cues", []))
        if not self._sub_busy:
            self.sub_lbl.set_label(f"{n} Zeilen · Text anklicken und ändern, Zeit mit ⇤/⇥ an den Abspielkopf." if n else
                                   ("Noch keine Untertitel. „Erstellen“ erkennt die Sprache in den Videos (dauert etwa halb "
                                    "so lang wie das Video)." if os.path.exists(WHISPER_PY) else
                                    "Spracherkennung fehlt: python3 -m venv ~/.local/share/scourge-whisper/venv && "
                                    "~/.local/share/scourge-whisper/venv/bin/pip install faster-whisper"))
        self._sub_ass = None
        self._sub_tex = {}
        self._sub_events = None
        if list_too:
            self.build_sub_list()
        if hasattr(self, "timeline"):                    # beim Aufbau gibt es die Zeitleiste noch nicht
            self.picture.queue_draw()
            if self.fs:
                self.fs.pic.queue_draw()
            self.timeline.queue_draw()

    def build_sub_list(self):
        while (w := self.sub_list.get_first_child()):
            self.sub_list.remove(w)
        for cue in self.subs.get("cues", []):
            row = Gtk.Box(spacing=4)
            row.append(self.button(fmt(cue["t0"]), lambda cue=cue: (self.stop(), self.seek(cue["t0"] + 0.01), self.keep_playhead_visible()),
                                   "Hinspringen"))
            e = Gtk.Entry(text=cue["text"], hexpand=True)
            e.add_css_class("pb")
            e.connect("changed", lambda en, cue=cue: self._sub_text_changed(cue, en.get_text()))
            row.append(e)
            for icon, tip, fn in (("⇤", "Beginn auf den Abspielkopf", lambda cue=cue: self.sub_time(cue, "t0")),
                                  ("⇥", "Ende auf den Abspielkopf", lambda cue=cue: self.sub_time(cue, "t1")),
                                  ("⤓", "Mit der nächsten Zeile zusammenführen", lambda cue=cue: self.sub_merge(cue)),
                                  ("󰅖", "Zeile löschen", lambda cue=cue: self.sub_delete(cue))):
                row.append(self.button(icon, fn, tip))
            self.sub_list.append(row)

    def _sub_cue(self, cue):
        return next((c for c in self.subs.get("cues", []) if c["id"] == cue["id"]), None)

    def _sub_text_changed(self, cue, text):
        if self._sub_edit_timer:
            GLib.source_remove(self._sub_edit_timer)

        def go():
            self._sub_edit_timer = None
            c = self._sub_cue(cue)
            if c is None or c["text"] == text:
                return False
            if self._tf_undo != ("subtext", cue["id"]):
                self.save_undo("Untertitel-Text")
                self._tf_undo = ("subtext", cue["id"])
            c = self._sub_cue(cue)
            c["text"] = text
            self.dirty = True
            self.refresh_subs(list_too=False)
            return False
        self._sub_edit_timer = GLib.timeout_add(400, go)

    def sub_time(self, cue, key):
        c = self._sub_cue(cue)
        if c is None:
            return
        T = self.playhead
        if (key == "t0" and T >= c["t1"] - 0.1) or (key == "t1" and T <= c["t0"] + 0.1):
            return self.tab.notify("Beginn muss vor dem Ende liegen.")
        self.save_undo("Untertitel-Zeit")
        self._tf_undo = None
        c = self._sub_cue(cue)
        c[key] = round(T, 3)
        self.dirty = True
        self.refresh_subs()

    def sub_merge(self, cue):
        cues = self.subs.get("cues", [])
        k = next((i for i, c in enumerate(cues) if c["id"] == cue["id"]), None)
        if k is None or k + 1 >= len(cues):
            return self.tab.notify("Danach kommt keine Zeile mehr.")
        self.save_undo("Untertitel zusammenführen")
        self._tf_undo = None
        cues = self.subs["cues"]
        a, b = cues[k], cues[k + 1]
        a.update(t1=b["t1"], text=a["text"] + " " + b["text"], w=(a.get("w") or []) + (b.get("w") or []))
        del cues[k + 1]
        self.dirty = True
        self.refresh_subs()

    def sub_delete(self, cue):
        self.save_undo("Untertitel löschen")
        self._tf_undo = None
        self.subs["cues"] = [c for c in self.subs.get("cues", []) if c["id"] != cue["id"]]
        self.dirty = True
        self.refresh_subs()

    def clear_subs(self):
        if not self.subs.get("cues"):
            return
        self.save_undo("Alle Untertitel löschen")
        self.subs = {**self.subs, "cues": []}
        self.dirty = True
        self.refresh_subs()

    def rechunk_subs(self):
        if not self.subs.get("words"):
            return self.tab.notify("Erst Untertitel erstellen.")
        self.save_undo("Untertitel neu aufteilen")
        self.subs = {**self.subs, "cues": sub_chunk(self.subs["words"], self.subs.get("style", "classic"))}
        self.dirty = True
        self.refresh_subs()

    def make_subs(self):
        if self._sub_busy:
            return
        if not os.path.exists(WHISPER_PY):
            return self.tab.notify("Spracherkennung fehlt – siehe Hinweis unter „Untertitel“.")
        snap = self.snapshot()
        snap.items = [i for i in snap.items if snap.sources[i["src"]]["has_video"] and snap.heard(i)]
        if not snap.items:
            return self.tab.notify("In den Videos ist kein Ton zum Erkennen.")
        snap.proj = dict(snap.proj, loud="off", duck=0, level=False)
        snap.has_video, snap.subs = False, {}
        snap.dur = max(i["pos"] + i["e"] - i["s"] for i in snap.items)
        lang = ("auto", "de", "en")[self.sub_lang.get_selected()]
        os.makedirs(SUB_DIR, exist_ok=True)
        wav = os.path.join(SUB_DIR, "sprache.mp3")
        js = os.path.join(SUB_DIR, "erkannt.json")
        try:
            args, _t = snap.build_cmd(wav, 3)
        except RuntimeError as e:
            return self.tab.notify(str(e))
        self._sub_busy = True
        self.sub_go.set_sensitive(False)
        self.sub_bar.set_fraction(0); self.sub_bar.set_visible(True)
        self.sub_lbl.set_label("Ton wird vorbereitet …")
        ref = weakref.ref(self)
        token = self.load_token

        def ui(fn):
            GLib.idle_add(lambda: (ref() and fn(ref()), False)[-1])

        def work():
            err, data = None, None
            try:
                subprocess.run(["ffmpeg", "-v", "error", "-y"] + ffmpeg_inputs(snap.sources) + args + [wav],
                               check=True, capture_output=True)
                p = subprocess.Popen([WHISPER_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), "whisper_job.py"),
                                      wav, js, lang, WHISPER_MODEL], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for line in p.stdout:
                    if line.startswith("P "):
                        a, b = (float(x) for x in line.split()[1:3])
                        ui(lambda pg, f=a / max(b, 0.1): (pg.sub_bar.set_fraction(min(0.99, f)),
                                                          pg.sub_lbl.set_label(f"Sprache wird erkannt … {int(f * 100)} %")))
                e = p.stderr.read()
                if p.wait() != 0:
                    raise RuntimeError((e.strip().splitlines() or ["?"])[-1][:120])
                data = json.load(open(js))
            except Exception as e:
                err = str(e)
            ui(lambda pg: pg._subs_done(token, data, err))
        threading.Thread(target=work, daemon=True).start()

    def _subs_done(self, token, data, err):
        self._sub_busy = False
        self.sub_go.set_sensitive(True)
        self.sub_bar.set_visible(False)
        if err or not data:
            self.refresh_subs()
            return self.tab.notify("Untertitel gingen nicht: " + (err or "?"))
        if token != self.load_token:
            return
        if not data["words"]:
            self.refresh_subs()
            return self.tab.notify("Keine Sprache gefunden.")
        self.save_undo("Untertitel erstellen")
        self._tf_undo = None
        self.subs = {**self.subs, "on": True, "words": data["words"], "lang": data.get("language"),
                     "cues": sub_chunk(data["words"], self.subs.get("style", "classic"))}
        self.dirty = True
        self.refresh_subs()
        self.tab.notify(f"{len(self.subs['cues'])} Untertitel-Zeilen ({data.get('language', '?')}).")

    # ----- Vorschau: Bild der aktuellen Zeile (gleiche ASS-Datei wie der Export)
    def sub_texture(self, T):
        sb = self.subs
        if not sb.get("on") or not sb.get("cues"):
            return None
        if self._sub_events is None:
            self._sub_events = sub_events(sb)
        ev = next(((a, b) for a, b, _t in self._sub_events if a <= T < b), None)
        if ev is None:
            return None
        W, H = self.out_size()
        if self._sub_ass is None:
            self._sub_ass = subs_ass(sb, W, H)
        key = (self._sub_ass, ev[0])
        if key in self._sub_tex:
            return self._sub_tex[key]
        nxt = [e for e in self._sub_events if e[0] >= ev[0]][:4]   # aktuelle + nächste vorbereiten
        for a, b, _t in nxt:
            k = (self._sub_ass, a)
            if k not in self._sub_tex and k not in self._sub_queue:
                self._sub_queue.append(k)
        self._sub_render_next((W, H), {a: (a + b) / 2 for a, b, _t in self._sub_events})
        return None

    def _sub_render_next(self, size, mids):
        if getattr(self, "_sub_rendering", False) or not self._sub_queue:
            return
        self._sub_rendering = True
        key = self._sub_queue.pop(0)
        ass, a = key
        t = mids.get(a, a + 0.05)
        W, H = size
        out = os.path.join(SUB_DIR, hashlib.md5(f"{ass}:{a:.3f}".encode()).hexdigest()[:16] + ".png")
        ref = weakref.ref(self)

        def work():
            if not os.path.exists(out):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                f"color=c=black@0:s={W}x{H}:r=1:d=1,format=rgba,setpts=PTS+{t:.3f}/TB",
                                "-vf", f"ass=filename='{ass}':alpha=1", "-frames:v", "1", out + ".part.png"], capture_output=True)
                if os.path.exists(out + ".part.png"):
                    os.replace(out + ".part.png", out)

            def done():
                pg = ref()
                if pg is None:
                    return False
                pg._sub_rendering = False
                if os.path.exists(out) and ass == pg._sub_ass:
                    try:
                        pg._sub_tex[key] = Gdk.Texture.new_from_filename(out)
                    except GLib.Error:
                        pass
                    pg.picture.queue_draw()
                    if pg.fs:
                        pg.fs.pic.queue_draw()
                pg._sub_render_next(size, mids)
                return False
            GLib.idle_add(done)
        threading.Thread(target=work, daemon=True).start()

    def set_ton(self, key, val):
        it = self.sel
        if self._tonlock or not it or not self.has_a(it):
            return
        if bool(it.get(key)) == bool(val) and it.get(key, 0) == val:
            return
        self.save_undo("Ton: " + ("Rauschen" if key == "nr" else "Wind & Brummen"))
        if val:
            it[key] = val
        else:
            it.pop(key, None)
        self.dirty = True
        self.timeline.queue_draw()

    def sync_ton_ui(self):
        if not hasattr(self, "ton_lbl"):
            return
        it = self.sel
        c = self.sources[it["src"]] if it else None
        ok = bool(it and self.has_a(it))
        self.nr_grid.set_sensitive(ok)
        self.probe_btn.set_sensitive(ok)
        self.beat_grid.set_sensitive(bool(c))
        if not it:
            self.ton_lbl.set_label("Erst ein Stück anklicken.")
        elif not ok:
            self.ton_lbl.set_label("Dieses Stück hat keinen Ton.")
        else:
            I = (c.get("ton") or {}).get("I")
            self.ton_lbl.set_label(f"{self.src_label(c)} · " + (f"Lautheit {I:.0f} LUFS" if I is not None else "wird gemessen …")
                                   + (f" · gleich laut: {level_gain(c):+.0f} dB" if self.proj.get("level") and I is not None else ""))
        self._tonlock = True
        self.nr_btns[(it or {}).get("nr", 0)].set_active(True)
        self.wind_btn.set_active(bool((it or {}).get("wind")))
        self.level_btn.set_active(bool(self.proj.get("level")))
        self._tonlock = False
        mus = self.beat_source(it)
        b = (mus or {}).get("beats")
        if b and len(b) > 3:
            d = sorted(y - x for x, y in zip(b, b[1:]))[len(b) // 2]
            self.beat_lbl.set_label(f"{len(b)} Beats · ≈ {60 / d:.0f} BPM ({self.src_label(mus)}). Stücke rasten an den Beats ein.")
        else:
            self.beat_lbl.set_label("Musik anklicken und „Erkennen“ – oder ein Video, unter dem Musik liegt.")

    def beat_source(self, it):
        """Musik zum Stück: das Stück selbst (wenn ohne Bild) oder Musik, die darunter/darüber gleichzeitig läuft."""
        if not it:
            return None
        c = self.sources[it["src"]]
        if not c["has_video"]:
            return c
        a, b = it["pos"], it["pos"] + self.length(it)
        for o in self.items:
            oc = self.sources[o["src"]]
            if not oc["has_video"] and oc["has_audio"] and o["pos"] < b and o["pos"] + self.length(o) > a:
                return oc
        return None

    def detect_beats(self):
        c = self.beat_source(self.sel)
        if not c:
            return self.tab.notify("Erst Musik anklicken (oder ein Video, unter dem Musik liegt).")
        if not shutil.which("aubiotrack"):
            return self.tab.notify("aubio fehlt (sudo pacman -S aubio).")
        self.beat_lbl.set_label("Beats werden gesucht …")

        def work():
            try:
                b = find_beats(c["path"])
            except Exception:
                b = None
            GLib.idle_add(done, b)

        def done(b):
            if not b:
                self.tab.notify("Keine Beats gefunden.")
            else:
                c["beats"] = b
                self.tab.notify(f"{len(b)} Beats gefunden.")
            self.sync_ton_ui()
            self.timeline.queue_draw()
            return False
        threading.Thread(target=work, daemon=True).start()

    def beat_times(self):
        """Projektzeiten aller erkannten Beats (aus Musik-Stücken)."""
        out = []
        for it in self.items:
            b = self.sources[it["src"]].get("beats")
            if b:
                out += [it["pos"] + t - it["s"] for t in b if it["s"] <= t <= it["e"]]
        return out

    def cut_on_beats(self, every):
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst das Video anklicken, das auf den Beat geschnitten werden soll.")
        mus = self.beat_source(it)
        if not mus or not mus.get("beats"):
            return self.tab.notify("Erst unter „Beats“ die Musik erkennen lassen.")
        a, b = it["pos"], it["pos"] + self.length(it)
        ts = sorted(t for t in self.beat_times() if a + 0.1 < t < b - 0.1)[::every]
        if not ts:
            return self.tab.notify("In diesem Stück liegt kein Beat.")
        self.save_undo("Auf Beats schneiden")
        cur = it
        for t in ts:
            cur = self.split_item(cur, t) or cur
        self.mark_dirty()
        self.after_edit()
        self.tab.notify(f"{len(ts)} Schnitte auf den Beat.")

    def _duck_step(self, T):
        """Vorschau-Ducking: Musik leiser, solange in einem Video gesprochen wird (Lautheitsverlauf > −40 LUFS)."""
        f = DUCK.get(self.proj.get("duck", 0), DUCK[0])[2]
        talk = False
        if f < 1:
            for it in self.items:
                c = self.sources[it["src"]]
                if c["has_video"] and self.heard(it) and it["pos"] <= T < it["pos"] + self.length(it):
                    M = (c.get("ton") or {}).get("M") or []
                    k = int((it["s"] + T - it["pos"]) * 10)
                    if 0 <= k < len(M) and max(M[max(0, k - 2):k + 3]) > -40:
                        talk = True
                        break
        target = f if talk else 1.0
        now = time.monotonic()
        dt = min(0.2, now - (self._duck_t or now))
        self._duck_t = now
        rate = 6.0 if target < self._duck_now else 1.5          # schnell runter, langsam wieder hoch
        self._duck_now += (target - self._duck_now) * min(1.0, dt * rate) if self.playing else (target - self._duck_now)

    def probe_listen(self):
        """5 s ab dem Abspielkopf mit den Ton-Filtern des Stücks rechnen und abspielen."""
        it = self._under_playhead() or self.sel
        if not it or not self.has_a(it):
            return self.tab.notify("Abspielkopf auf ein Stück mit Ton stellen.")
        c = self.sources[it["src"]]
        local = it["s"] + max(0.0, self.playhead - it["pos"])
        clean = ",".join(x for x in (WIND if it.get("wind") else "", NR.get(it.get("nr", 0), "")) if x) or "anull"
        os.makedirs(TON_DIR, exist_ok=True)
        out = os.path.join(TON_DIR, "probe.wav")
        self.stop()
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{local:.3f}", "-t", "5", "-i", c["path"], "-vn",
                            "-af", clean, out], capture_output=True)
        if r.returncode:
            return self.tab.notify("Probehören ging nicht.")
        old = getattr(self, "_probe_media", None)
        if old:
            retire_media(old, None)
        m = Gtk.MediaFile.new_for_filename(out)
        self._probe_media = m
        m.play()
        self.tab.notify("Probehören: 5 s mit Filter.")

    def musicalist_tracks(self):
        """Offline gespeicherte Titel (sofort nutzbar) und der Hörverlauf (wird geladen) aus musicalist."""
        out, seen = [], set()
        try:
            idx = json.load(open(os.path.join(MUSICALIST_OFF, "index.json")))
            for vid, t in idx.items():
                f = os.path.join(MUSICALIST_OFF, t.get("file", ""))
                if os.path.exists(f):
                    out.append({"id": vid, "title": t.get("title") or vid, "artist": t.get("artist") or "", "file": f})
                    seen.add(vid)
        except (OSError, ValueError, AttributeError):
            pass
        try:
            for t in json.load(open(MUSICALIST_HIST)):
                vid = t.get("videoId")
                if vid and vid not in seen and not str(vid).startswith(("local:", "pod:")):
                    out.append({"id": vid, "title": t.get("title") or vid, "artist": t.get("artist") or "", "file": None})
                    seen.add(vid)
        except (OSError, ValueError, TypeError):
            pass
        return out

    def refresh_musicalist(self):
        while (w := self.mu_box.get_first_child()):
            self.mu_box.remove(w)
        tracks = self.musicalist_tracks()
        self.mu_card.set_visible(bool(tracks))
        q = self.mu_entry.get_text().strip().lower()
        hits = [t for t in tracks if q in (t["title"] + " " + t["artist"]).lower()][:8]
        for t in hits:
            b = Gtk.Button()
            b.add_css_class("flat"); b.add_css_class("ton-row")
            row = Gtk.Box(spacing=8)
            ic = Gtk.Label(label="󰋋" if t["file"] else "󰅢")
            ic.set_tooltip_text("offline gespeichert – sofort da" if t["file"] else "wird von YouTube Music geladen")
            row.append(ic)
            nm = Gtk.Label(label=f"{t['title']} · {t['artist']}" if t["artist"] else t["title"], xalign=0, hexpand=True,
                           ellipsize=3)
            row.append(nm)
            b.set_child(row)
            b.set_tooltip_text("Als Musik ab 0:00 auf eine freie Spur legen")
            b.connect("clicked", lambda *_, t=t: self.add_musicalist(t))
            self.mu_box.append(b)
        if tracks and not hits:
            self.mu_box.append(self.note("Nichts gefunden."))

    def add_musicalist(self, t):
        if t["file"]:                                    # Kopie mit lesbarem Namen: bleibt, auch wenn musicalist aufräumt
            os.makedirs(YT_DIR, exist_ok=True)
            safe = "".join(ch for ch in f"{t['artist']} – {t['title']}" if ch not in '/\\:*?"<>|')[:90]
            dst = os.path.join(YT_DIR, f"{safe} [{t['id']}]{os.path.splitext(t['file'])[1]}")
            if not os.path.exists(dst):
                shutil.copyfile(t["file"], dst)
            if self.sources:
                self.add_clips([dst])
            else:
                self.load(dst)
            return self.tab.notify(f"Musik: {t['title']}")
        self.yt_entry.set_text(f"https://music.youtube.com/watch?v={t['id']}")
        self.yt_add(audio=True)

    # ================= Automatik: Stille, Szenen, Stabilisieren, Auto-Hochkant =================
    def build_auto_card(self, p):
        c = self.card(p, "Automatik")
        self.auto_lbl = self.note("Für das markierte Stück:")
        c.append(self.auto_lbl)
        self.auto_grid = self.grid([
            self.tile("󰝞", "Stille raus", self.cut_silence, "Pausen ohne Ton herausschneiden – alles danach rückt nach"),
            self.tile("󰒮", "Szenen teilen", self.split_scenes, "Stück an jedem Szenenwechsel teilen"),
            self.tile("󰄄", "Stabilisieren", self.stabilize, "Verwackeltes Video ruhig stellen (neuer Clip, „Original“ holt es zurück)"),
            self.tile("󰹑", "Auto-Hochkant", self.auto_reframe, "Für 9:16: der Ausschnitt folgt Gesichtern oder der Bewegung")], cols=4)
        c.append(self.auto_grid)
        l = Gtk.Label(label="Stille ab", xalign=0)
        l.add_css_class("keys-title")
        c.append(l)
        tiles, group = [], None
        self.sil_btns = {}
        for key, (name, db) in SILENCE_DB.items():
            b = self.tile({"quiet": "󰖁", "normal": "󰕿", "loud": "󰕾"}[key], name,
                          lambda btn, key=key: btn.get_active() and setattr(self, "sil_mode", key),
                          f"Leiser als {db} dB gilt als Pause" + (" – auch leises Rauschen zählt noch als Ton" if key == "quiet" else
                                                                 " – gut bei lauter Umgebung" if key == "loud" else ""),
                          toggle=True, active=key == "normal", group=group)
            group = group or b
            self.sil_btns[key] = b
            tiles.append(b)
        self.sil_mode = "normal"
        c.append(self.grid(tiles, cols=3))
        self.stab_strong = self.tile("󰄄", "Stark beruhigen", lambda b: None, "Stärker glätten (für sehr wackelige Handyaufnahmen)",
                                     toggle=True)
        c.append(self.grid([self.stab_strong], cols=1))
        self.auto_bar = Gtk.ProgressBar(visible=False)
        self.auto_bar.add_css_class("pb")
        c.append(self.auto_bar)

    def _auto_target(self, need_video=True):
        it = self.sel
        if not it:
            self.tab.notify("Erst ein Stück anklicken.")
            return None
        c = self.sources[it["src"]]
        if need_video and (not self.has_v(it) or c.get("img")):
            self.tab.notify("Das geht nur mit einem Video-Stück.")
            return None
        return it

    def _auto_run(self, work, done, label):
        """Rechnen im Hintergrund, Ergebnis auf dem Haupt-Thread anwenden."""
        self.auto_grid.set_sensitive(False)
        self.auto_bar.set_fraction(0); self.auto_bar.set_visible(True); self.auto_bar.pulse()
        self.auto_lbl.set_label(label)
        ref = weakref.ref(self)
        token = self.load_token

        def prog(f):
            GLib.idle_add(lambda: (ref() and ref().auto_bar.set_fraction(min(0.99, f)), False)[-1])

        def run():
            try:
                res, err = work(prog), None
            except Exception as e:
                res, err = None, str(e)

            def fin():
                pg = ref()
                if pg is None:
                    return False
                pg.auto_grid.set_sensitive(True)
                pg.auto_bar.set_visible(False)
                pg.auto_lbl.set_label("Für das markierte Stück:")
                if err:
                    pg.tab.notify("Ging nicht: " + err)
                elif token == pg.load_token:
                    done(res)
                return False
            GLib.idle_add(fin)
        threading.Thread(target=run, daemon=True).start()

    def cut_silence(self):
        it = self._auto_target(need_video=False)
        if not it:
            return
        c = self.sources[it["src"]]
        if not self.has_a(it):
            return self.tab.notify("Das Stück hat keinen Ton.")
        db, path, s0, e0, iid = SILENCE_DB[self.sil_mode][1], c["path"], it["s"], it["e"], it["id"]

        def done(sil):
            pad = 0.12                                    # etwas Luft vor und nach dem Gesprochenen
            cut = [(a + pad, b - pad) for a, b in sil if b - a > 2 * pad + 0.25]
            cur = next((i for i in self.items if i["id"] == iid), None)
            if not cut or cur is None:
                return self.tab.notify("Keine Pausen gefunden.")
            keep, t = [], cur["s"]
            for a, b in cut:
                if a > t + 0.05:
                    keep.append((t, a))
                t = max(t, b)
            if cur["e"] > t + 0.05:
                keep.append((t, cur["e"]))
            self.save_undo("Stille raus")
            cur = next(i for i in self.items if i["id"] == iid)
            old_len, pos = self.length(cur), cur["pos"]
            removed = old_len - sum(b - a for a, b in keep)
            for o in self.items:                          # Folgendes auf der Spur rückt nach
                if o is not cur and o["lane"] == cur["lane"] and o["pos"] >= pos + old_len - 1e-6:
                    o["pos"] -= removed
            idx = self.items.index(cur)
            self.items.remove(cur)
            new = []
            for a, b in keep:
                n_ = dict(cur, id=self._next_id, s=a, e=b, pos=pos)
                for k in ("tin", "tout", "ain", "aout", "axf"):
                    n_.pop(k, None)
                self._next_id += 1
                new.append(n_)
                pos += b - a
            if new:
                new[0].update({k: cur[k] for k in ("tin", "ain", "axf") if k in cur})
                new[-1].update({k: cur[k] for k in ("tout", "aout") if k in cur})
            self.items[idx:idx] = new
            self.sel = new[0] if new else None
            self.mark_dirty()
            self.after_edit()
            self.tab.notify(f"{len(cut)} Pause(n) entfernt, {fmt(removed, False)} kürzer.")
        self._auto_run(lambda prog: find_silence(path, s0, e0, db), done, "Suche Pausen …")

    def split_scenes(self):
        it = self._auto_target()
        if not it:
            return
        c = self.sources[it["src"]]
        path, s0, e0, iid = c["path"], it["s"], it["e"], it["id"]

        def done(cuts):
            cur = next((i for i in self.items if i["id"] == iid), None)
            ts = [cur["pos"] + t - cur["s"] for t in cuts if cur and cur["s"] + 0.3 < t < cur["e"] - 0.3] if cur else []
            if not ts:
                return self.tab.notify("Keine Szenenwechsel gefunden.")
            self.save_undo("Szenen teilen")
            cur = next(i for i in self.items if i["id"] == iid)
            for T in ts:
                cur = self.split_item(cur, T) or cur
            self.mark_dirty()
            self.after_edit()
            self.tab.notify(f"{len(ts)} Szenenwechsel – Stück geteilt.")
        self._auto_run(lambda prog: find_scenes(path, s0, e0), done, "Suche Szenenwechsel …")

    def stabilize(self):
        it = self._auto_target()
        if not it:
            return
        c = self.sources[it["src"]]
        cc = {k: c.get(k) for k in ("path", "has_audio", "bits", "hdr")}
        job = {"id": it["id"], "src": it["src"], "s": it["s"], "e": it["e"], "token": self.load_token}
        strength = 2 if self.stab_strong.get_active() else 1
        self._auto_run(lambda prog: stab_bake(cc, job["s"], job["e"], strength, prog),
                       lambda out: self._derived_done(job, out, "Stabilisiert"), "Video wird stabilisiert …")

    def _derived_done(self, job, out, label):
        """Stück durch einen neu berechneten Clip ersetzen (gleiche Länge); „Original“ holt das alte zurück."""
        it = next((i for i in self.items if i["id"] == job["id"]), None)
        if it is None or it["src"] != job["src"]:
            return self.tab.notify("Fertig, aber das Stück gibt es nicht mehr.")
        old = self.sources[it["src"]]
        nc = self.probe(out)
        root = (old.get("derived") or {}).get("root") or {"path": old["path"], "s": job["s"], "e": job["e"]}
        nc["derived"] = {"label": label, "root": root}
        self.save_undo(label)
        self.sources.append(nc)
        self.setup_play(nc, self.load_token)
        it["src"], it["s"], it["e"] = len(self.sources) - 1, 0.0, nc["dur"]
        if it.get("kf") or it.get("masks"):              # gleiche Zeitachse ab Stückanfang
            sh = job["s"]
            if it.get("kf"):
                it["kf"] = {k: [[round(t - sh, 4), v] for t, v in pts] for k, pts in it["kf"].items()}
            if it.get("masks"):
                it["masks"] = [m | ({"track": [[round(q[0] - sh, 4)] + q[1:] for q in m["track"]]} if m.get("track") else {})
                               for m in it["masks"]]
        self.mark_dirty()
        self.after_edit()
        self.sync_players(self.playhead, force=True)
        threading.Thread(target=self.make_strips, args=(nc, self.load_token), daemon=True).start()
        self.tab.notify(f"{label}: fertig.")

    def auto_reframe(self):
        it = self._auto_target()
        if not it:
            return
        if not (os.path.exists(WHISPER_PY) and os.path.exists(FACE_MODEL)):
            return self.tab.notify("Dafür fehlt opencv (Umgebung ~/.local/share/scourge-whisper).")
        c = self.sources[it["src"]]
        W, H = self.out_size()
        if c["w"] / c["h"] <= W / H + 0.01:
            return self.tab.notify("Das Video ist nicht breiter als das Projekt – erst unter „Format“ z. B. Hochkant 9:16 wählen.")
        os.makedirs(SUB_DIR, exist_ok=True)
        out = os.path.join(SUB_DIR, "fokus.json")
        args = ["focus", c["path"], f"{it['s']:.3f}", f"{it['e']:.3f}", FACE_MODEL, out]
        iid = it["id"]

        def work(prog):
            p_ = subprocess.Popen([WHISPER_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), "track_job.py")] + args,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for line in p_.stdout:
                if line.startswith("P "):
                    prog(float(line.split()[1]))
            e = p_.stderr.read()
            if p_.wait() != 0:
                raise RuntimeError(([l for l in e.strip().splitlines() if "WARN" not in l] or ["?"])[-1][:120])
            return json.load(open(out))

        def done(data):
            cur = next((i for i in self.items if i["id"] == iid), None)
            pts = data.get("focus") or []
            if cur is None or not pts:
                return
            us = [u for _t, u, _s in pts]
            k = 6                                         # ±0,6 s glätten: ruhiger Kameraschwenk statt Zucken
            sm = [sum(us[max(0, i - k):i + k + 1]) / len(us[max(0, i - k):i + k + 1]) for i in range(len(us))]
            t0 = TF_DEFAULT | {"fit": "fill", "scale": tf_of(cur)["scale"]}
            _cx, _cy, cw, _ch, *_ = layer_geom(c["w"] / c["h"], t0, W, H, True)
            lim = max(0.0, (cw - W) / 2 / W)
            kx = []
            for i in range(0, len(pts), 5):               # alle 0,5 s ein Keyframe
                x = max(-lim, min(lim, (0.5 - sm[i]) * cw / W))
                kx.append([round(pts[i][0], 3), round(x, 4)])
            self.save_undo("Auto-Hochkant")
            cur = next(i for i in self.items if i["id"] == iid)
            cur["tf"] = {**(cur.get("tf") or {}), "fit": "fill"}
            cur["kf"] = {**(cur.get("kf") or {}), "x": kx}
            self.dirty = True
            self.refresh_stage()
            self.sync_tf_ui()
            faces = sum(1 for p_ in pts if p_[2] == "gesicht")
            self.tab.notify(f"Auto-Hochkant: Ausschnitt folgt {'Gesichtern' if faces > len(pts) / 3 else 'der Bewegung'} "
                            f"({len(kx)} Keyframes).")
        self._auto_run(work, done, "Suche, wohin geschaut wird …")

    # ================= Unkenntlich machen (Masken) =================
    def cur_mask(self):
        it = self.sel
        return next((m for m in (it or {}).get("masks") or [] if m.get("id") == getattr(self, "mask_sel", None)), None)

    def build_mask_card(self, p):
        c = self.card(p, "Unkenntlich machen")
        self._masklock = False
        self.mask_sel = None
        self.mask_lbl = self.note("")
        c.append(self.mask_lbl)
        self.mask_tools = self.grid([
            self.tile("󰹞", "Fläche", self.add_mask, "Neue Fläche in der Bildmitte – in der Vorschau ziehen, Strg+Mausrad = Größe"),
            self.tile("󰋵", "Gesichter", self.find_faces, "Gesichter im markierten Stück finden und automatisch verwischen"),
            self.tile("󰊕", "Mitlaufen", self.track_mask, "Die markierte Fläche folgt ab dem Abspielkopf dem Inhalt darunter"),
            self.tile(I["delete"], "Entfernen", self.del_mask, "Markierte Fläche löschen")], cols=4)
        c.append(self.mask_tools)
        self.mask_bar = Gtk.ProgressBar(visible=False)
        self.mask_bar.add_css_class("pb")
        c.append(self.mask_bar)
        self.mask_list = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4, column_spacing=4,
                                     row_spacing=4, homogeneous=True)
        c.append(self.mask_list)
        tiles, group = [], None
        self.mask_mode_btns = {}
        for key, (name, icon) in MASK_MODES.items():
            b = self.tile(icon, name, lambda btn, key=key: btn.get_active() and self.set_mask("mode", key), {
                "blur": "Weich verwischen", "pixel": "Grob verpixeln (Vorschau zeigt es als starke Unschärfe)",
                "black": "Schwarzer Balken"}[key], toggle=True, active=key == "blur", group=group)
            group = group or b
            self.mask_mode_btns[key] = b
            tiles.append(b)
        for key, icon, name in (("rect", "󰝤", "Rechteck"), ("oval", "󰝥", "Oval")):
            b = self.tile(icon, name, lambda btn, key=key: btn.get_active() and self.set_mask("shape", key),
                          f"Form: {name}", toggle=True, active=key == "rect",
                          group=None if key == "rect" else self._shape_first)
            if key == "rect":
                self._shape_first = b
            self.mask_mode_btns["shape_" + key] = b
            tiles.append(b)
        self.mask_opts = self.grid(tiles, cols=5)
        c.append(self.mask_opts)
        row = Gtk.Box(spacing=8)
        l = Gtk.Label(label="Stärke", xalign=0, width_chars=11)
        l.add_css_class("note")
        self.mask_str = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.mask_str.set_hexpand(True); self.mask_str.add_css_class("pb")
        self.mask_str.connect("value-changed", lambda sc: self.set_mask("s", round(sc.get_value() / 100, 3)))
        row.append(l); row.append(self.mask_str)
        c.append(row)
        self.mask_row = row

    def sync_mask_ui(self):
        if not hasattr(self, "mask_lbl"):
            return
        it = self.sel
        ok = bool(it) and self.has_v(it)
        masks = (it or {}).get("masks") or []
        if self.mask_sel not in [m["id"] for m in masks]:
            self.mask_sel = masks[0]["id"] if masks else None
        m = self.cur_mask()
        self.mask_tools.set_sensitive(ok)
        self.mask_opts.set_sensitive(m is not None)
        self.mask_row.set_sensitive(m is not None)
        have_cv = os.path.exists(WHISPER_PY) and os.path.exists(FACE_MODEL)
        self.mask_lbl.set_label("Erst ein Video-Stück anklicken." if not ok else
                                (f"{len(masks)} Fläche(n). Markierte Fläche in der Vorschau ziehen, Strg+Mausrad = Größe." if masks
                                 else "Gesichter, Kennzeichen oder Namen verbergen: „Fläche“ oder „Gesichter“.")
                                + ("" if have_cv else " (Mitlaufen/Gesichter brauchen opencv in ~/.local/share/scourge-whisper.)"))
        while (w := self.mask_list.get_first_child()):
            self.mask_list.remove(w)
        for k, mm in enumerate(masks):
            b = self.button(("󰄬 " if mm["id"] == self.mask_sel else "") + f"Fläche {k + 1}" + (" · läuft mit" if mm.get("track") else ""),
                            lambda mm=mm: self._pick_mask(mm["id"]), "Diese Fläche bearbeiten")
            self.mask_list.append(b)
        if m is not None:
            self._masklock = True
            self.mask_mode_btns[m.get("mode", "blur")].set_active(True)
            self.mask_mode_btns["shape_" + m.get("shape", "rect")].set_active(True)
            self.mask_str.set_value(m.get("s", 0.5) * 100)
            self._masklock = False
        self.picture.queue_draw()

    def _pick_mask(self, mid):
        self.mask_sel = mid
        self.sync_mask_ui()

    def add_mask(self):
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst ein Video-Stück anklicken.")
        self.save_undo("Fläche")
        mid = max([m["id"] for m in it.get("masks") or []] + [0]) + 1
        it["masks"] = (it.get("masks") or []) + [{"id": mid, "box": [0.5, 0.5, 0.3, 0.3], "mode": "blur", "shape": "rect", "s": 0.5}]
        self.mask_sel = mid
        self.dirty = True
        self.refresh_stage()
        self.sync_mask_ui()

    def del_mask(self):
        it, m = self.sel, self.cur_mask()
        if m is None:
            return self.tab.notify("Keine Fläche markiert.")
        self.save_undo("Fläche löschen")
        it["masks"] = [x for x in it["masks"] if x["id"] != m["id"]]
        if not it["masks"]:
            it.pop("masks")
        self.dirty = True
        self.refresh_stage()
        self.sync_mask_ui()

    def set_mask(self, key, val):
        if self._masklock:
            return
        m = self.cur_mask()
        if m is None or m.get(key) == val:
            return
        if self._tf_undo != ("maskset", m["id"], key):
            self.save_undo("Fläche ändern")
            self._tf_undo = ("maskset", m["id"], key)
        if self._tf_timer:
            GLib.source_remove(self._tf_timer)
        self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        m = self.cur_mask()
        m[key] = val
        self.dirty = True
        self.picture.queue_draw()

    def _src_box(self, it, T, box):
        """Fläche (Bildanteile) → Box in Quellpixeln (für opencv); Umkehrung von _frame_box."""
        c = self.sources[it["src"]]
        W, H = self.out_size()
        cx, cy, cw, ch, fw, fh, ox, oy = layer_geom(c["w"] / c["h"], tf_at(it, T), W, H, self.proj["fill"])
        x0, y0 = cx + ox, cy + oy
        u0 = ((box[0] - box[2] / 2) * W - x0) / fw
        v0 = ((box[1] - box[3] / 2) * H - y0) / fh
        return [u0 * c["w"], v0 * c["h"], box[2] * W / fw * c["w"], box[3] * H / fh * c["h"]]

    def _frame_box(self, it, T, sb, size):
        """Box in Quellpixeln (x, y, w, h) → Fläche als Bildanteile (Mitte x, Mitte y, Breite, Höhe)."""
        c = self.sources[it["src"]]
        sw, sh = size
        W, H = self.out_size()
        cx, cy, cw, ch, fw, fh, ox, oy = layer_geom(c["w"] / c["h"], tf_at(it, T), W, H, self.proj["fill"])
        x0, y0 = cx + ox, cy + oy
        X = x0 + sb[0] / sw * fw
        Y = y0 + sb[1] / sh * fh
        w, h = sb[2] / sw * fw, sb[3] / sh * fh
        return [round((X + w / 2) / W, 4), round((Y + h / 2) / H, 4), round(w / W, 4), round(h / H, 4)]

    def _cv_job(self, args, done, label):
        if not os.path.exists(WHISPER_PY):
            return self.tab.notify("opencv fehlt (Umgebung ~/.local/share/scourge-whisper).")
        self.mask_bar.set_fraction(0); self.mask_bar.set_visible(True)
        self.mask_tools.set_sensitive(False)
        self.mask_lbl.set_label(label)
        ref = weakref.ref(self)
        token = self.load_token

        def work():
            err, data = None, None
            out = args[-1]
            try:
                p_ = subprocess.Popen([WHISPER_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), "track_job.py")] + args,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for line in p_.stdout:
                    if line.startswith("P "):
                        f = float(line.split()[1])
                        GLib.idle_add(lambda f=f: (ref() and ref().mask_bar.set_fraction(f), False)[-1])
                e = p_.stderr.read()
                if p_.wait() != 0:
                    raise RuntimeError(([l for l in e.strip().splitlines() if "WARN" not in l] or ["?"])[-1][:120])
                data = json.load(open(out))
            except Exception as ex:
                err = str(ex)

            def fin():
                pg = ref()
                if pg is None:
                    return False
                pg.mask_bar.set_visible(False)
                pg.mask_tools.set_sensitive(True)
                if err:
                    pg.tab.notify("Ging nicht: " + err)
                elif token == pg.load_token:
                    done(data)
                pg.sync_mask_ui()
                return False
            GLib.idle_add(fin)
        threading.Thread(target=work, daemon=True).start()

    def track_mask(self):
        it, m = self.sel, self.cur_mask()
        if m is None:
            return self.tab.notify("Erst eine Fläche anlegen und auf das Objekt schieben.")
        T = max(it["pos"], min(self.playhead, it["pos"] + self.length(it) - 0.2))
        a = it["s"] + (T - it["pos"])
        box = self._src_box(it, T, mask_box(m, it, T))
        os.makedirs(SUB_DIR, exist_ok=True)
        out = os.path.join(SUB_DIR, "spur.json")
        mid = m["id"]

        def done(data):
            it2 = next((i for i in self.items if i["id"] == it["id"]), None)
            mm = next((x for x in (it2 or {}).get("masks") or [] if x["id"] == mid), None)
            if mm is None:
                return
            self.save_undo("Fläche mitlaufen lassen")
            it2 = next(i for i in self.items if i["id"] == it["id"])
            mm = next(x for x in it2["masks"] if x["id"] == mid)
            pts = []
            for t, x, y, w, h in data["boxes"]:
                Tp = it2["pos"] + t - it2["s"]
                pts.append([t] + self._frame_box(it2, Tp, [x, y, w, h], data["size"]))
            before = [[it2["s"]] + list(mask_box(mm, it2, it2["pos"]))] if a > it2["s"] + 0.05 else []
            mm["track"] = before + pts
            self.dirty = True
            self.refresh_stage()
            self.tab.notify(f"Fläche läuft mit ({len(pts)} Punkte).")
        self._cv_job(["track", self.sources[it["src"]]["path"], f"{a:.3f}", f"{it['e']:.3f}"] +
                     [f"{v:.1f}" for v in box] + [out], done, "Fläche folgt dem Inhalt … wird berechnet.")

    def find_faces(self):
        it = self.sel
        if not it or not self.has_v(it) or self.sources[it["src"]].get("img"):
            return self.tab.notify("Erst ein Video-Stück anklicken.")
        if not os.path.exists(FACE_MODEL):
            return self.tab.notify("Gesichtsmodell fehlt (~/.local/share/scourge-whisper/modelle).")
        os.makedirs(SUB_DIR, exist_ok=True)
        out = os.path.join(SUB_DIR, "gesichter.json")

        def done(data):
            tracks = data.get("tracks") or []
            if not tracks:
                return self.tab.notify("Keine Gesichter gefunden.")
            self.save_undo("Gesichter verwischen")
            it2 = next(i for i in self.items if i["id"] == it["id"])
            masks = it2.get("masks") or []
            mid = max([m["id"] for m in masks] + [0])
            for tr in tracks:
                mid += 1
                pts = []
                for t, x, y, w, h in tr:                 # etwas größer als das Gesicht, oval
                    g = 0.25
                    pts.append([t] + self._frame_box(it2, it2["pos"] + t - it2["s"], [x - w * g, y - h * g, w * (1 + 2 * g),
                                                                                       h * (1 + 2 * g)], data["size"]))
                masks.append({"id": mid, "track": pts, "mode": "blur", "shape": "oval", "s": 0.6})
            it2["masks"] = masks
            self.mask_sel = masks[-1]["id"]
            self.dirty = True
            self.refresh_stage()
            self.tab.notify(f"{len(tracks)} Gesicht(er) gefunden und verwischt.")
        self._cv_job(["faces", self.sources[it["src"]]["path"], f"{it['s']:.3f}", f"{it['e']:.3f}", FACE_MODEL, out],
                     done, "Gesichter werden gesucht …")

    # ================= Effekte: Greenscreen, Bewegungsunschärfe =================
    def build_fx_card(self, p):
        c = self.card(p, "Effekte")
        gl = Gtk.Label(label="Greenscreen", xalign=0)
        gl.add_css_class("keys-title")
        c.append(gl)
        self.key_color = "#00ff00"
        row = Gtk.Box(spacing=6)
        self.key_btns = {}
        group = None
        for col, name in (("#00ff00", "Grün"), ("#0000ff", "Blau")):
            b = self.toggle(name, col == "#00ff00", f"{name} ausstanzen",
                            lambda btn, col=col: btn.get_active() and setattr(self, "key_color", col))
            if group:
                b.set_group(group)
            group = group or b
            self.key_btns[col] = b
            row.append(b)
        self.key_custom = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        self.key_custom.set_tooltip_text("Eigene Farbe ausstanzen")
        self.key_custom.connect("notify::rgba", lambda b, *_: setattr(self, "key_color", "#%02x%02x%02x" % tuple(
            int(round(v * 255)) for v in (b.get_rgba().red, b.get_rgba().green, b.get_rgba().blue))))
        row.append(self.key_custom)
        c.append(row)
        self.key_scales = {}
        for key, name, lo, hi, val in (("sim", "Toleranz", 5, 50, 25), ("blend", "Weiche Kante", 0, 30, 8)):
            r = Gtk.Box(spacing=8)
            l = Gtk.Label(label=name, xalign=0, width_chars=11)
            l.add_css_class("note")
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
            sc.set_value(val); sc.set_hexpand(True); sc.add_css_class("pb")
            r.append(l); r.append(sc)
            c.append(r)
            self.key_scales[key] = sc
        self.key_bar = Gtk.ProgressBar(visible=False)
        self.key_bar.add_css_class("pb")
        c.append(self.key_bar)
        self.key_btn = self.button("󰒉  Ausstanzen", self.apply_key, "Farbe im markierten Stück durchsichtig machen – darunter "
                                   "liegende Spuren scheinen durch. „Original“ (Tempo & Zeit) holt den Clip zurück.", small=False)
        c.append(self.key_btn)
        bl = Gtk.Label(label="Bewegungsunschärfe", xalign=0)
        bl.add_css_class("keys-title")
        c.append(bl)
        c.append(self.grid([
            self.tile("󰗗", "Leicht", lambda: self.quick_motion_blur(1), "Natürliche Bewegungsunschärfe wie bei einer Filmkamera "
                      "(180°-Verschluss) – Tempo bleibt"),
            self.tile("󰗖", "Stark", lambda: self.quick_motion_blur(2), "Lange Wischspuren (360°) – Tempo bleibt")], cols=2))

    def quick_motion_blur(self, level):
        self.tempo = {"speed": 1.0, "ramp": None, "rev": False, "smooth": False, "blur": level}
        self.apply_tempo()

    def apply_key(self):
        it = self.sel
        if not it or not self.has_v(it) or self.sources[it["src"]].get("img"):
            return self.tab.notify("Erst ein Video-Stück anklicken.")
        c = self.sources[it["src"]]
        cc = {k: c.get(k) for k in ("path", "has_audio")}
        sim, blend = self.key_scales["sim"].get_value() / 100, self.key_scales["blend"].get_value() / 100
        col, job = self.key_color, {"id": it["id"], "token": self.load_token, "src": it["src"], "s": it["s"], "e": it["e"]}
        self.key_btn.set_sensitive(False)
        self.key_bar.set_fraction(0); self.key_bar.set_visible(True)
        ref = weakref.ref(self)

        def prog(f):
            GLib.idle_add(lambda: (ref() and ref().key_bar.set_fraction(min(0.99, f)), False)[-1])

        def work():
            try:
                out, err = key_bake(cc, job["s"], job["e"], col, sim, blend, prog), None
            except Exception as e:
                out, err = None, str(e)
            GLib.idle_add(lambda: (ref() and ref()._chroma_done(job, out, err, col), False)[-1])
        threading.Thread(target=work, daemon=True).start()

    def _chroma_done(self, job, out, err, col):
        self.key_btn.set_sensitive(True)
        self.key_bar.set_visible(False)
        if err or not out:
            return self.tab.notify("Ausstanzen ging nicht: " + (err or "?"))
        it = next((i for i in self.items if i["id"] == job["id"]), None)
        if job["token"] != self.load_token or it is None or it["src"] != job["src"]:
            return
        old = self.sources[it["src"]]
        nc = self.probe(out)
        root = (old.get("derived") or {}).get("root") or {"path": old["path"], "s": job["s"], "e": job["e"]}
        nc.update(alpha=True, vp9a=True, derived={"label": "Greenscreen", "root": root})
        self.save_undo("Greenscreen")
        self.sources.append(nc)
        self.setup_play(nc, self.load_token)
        it["src"], it["s"], it["e"] = len(self.sources) - 1, 0.0, nc["dur"]
        self.mark_dirty()
        self.after_edit()
        self.sync_players(self.playhead, force=True)
        threading.Thread(target=self.make_strips, args=(nc, self.load_token), daemon=True).start()
        self.tab.notify("Ausgestanzt – darunterliegende Spuren scheinen durch.")

    # ----- Übergänge und Blenden
    TR_ICONS = {"none": "󰜺", "soft": "◐", "black": "●", "flash": "✦", "blur": "◌", "zoom": "⤢", "whip": "⇉", "white": "○"}
    TR_TIPS = {"none": "Harter Schnitt",
               "soft": "Weiches Überblenden – sanft an- und auslaufend",
               "black": "Filmisch durch Schwarz: das alte Bild versinkt, das neue taucht auf",
               "flash": "Kurzer heller Blitz – für Tempo und Musik-Schläge",
               "blur": "Das alte Bild verschwimmt, das neue wird aus der Unschärfe scharf",
               "zoom": "Durch das Bild hindurch zoomen, mit Bewegungsunschärfe",
               "whip": "Schneller Kameraschwenk zur Seite mit Bewegungsunschärfe"}

    def build_trans_card(self, p):
        c = self.card(p, "Übergänge")
        self._trlock = False
        self.tr_btns = {"tin": {}, "tout": {}}
        self.tr_spins = {}
        for key, title, opts in (("tin", "Anfang", ["none"] + list(TRANS)), ("tout", "Ende", ["none", "black", "white", "blur"])):
            l = Gtk.Label(label=title, xalign=0)
            l.add_css_class("keys-title")
            c.append(l)
            lbl = self.note("")
            c.append(lbl)
            self.tr_btns[key]["_lbl"] = lbl
            tiles, group = [], None
            for t in opts:
                name = "Keiner" if t == "none" else (TRANS[t][0] if key == "tin" else {"black": "Schwarz", "white": "Weiß",
                                                                                        "blur": "Unschärfe"}[t])
                b = self.tile(self.TR_ICONS[t], name, lambda btn, key=key, t=t: btn.get_active() and self.set_trans(key, t),
                              self.TR_TIPS.get(t, "") if key == "tin" else
                              {"none": "Kein Ausblenden", "black": "Zum Schluss in Schwarz ausblenden",
                               "white": "Zum Schluss in Weiß ausblenden", "blur": "Zum Schluss verschwimmen und ausblenden"}[t],
                              toggle=True, active=t == "none", group=group)
                group = group or b
                self.tr_btns[key][t] = b
                tiles.append(b)
            g = self.grid(tiles, cols=4)
            self.tr_btns[key]["_grid"] = g
            c.append(g)
            row = Gtk.Box(spacing=8)
            dl = Gtk.Label(label="Dauer", xalign=0)
            dl.add_css_class("note")
            sp = Gtk.SpinButton.new_with_range(0.1, 3.0, 0.1)
            sp.set_digits(1)
            sp.add_css_class("pb")
            sp.connect("value-changed", lambda s_, key=key: self._trlock or self.set_trans_d(key, round(s_.get_value(), 2)))
            row.append(dl); row.append(sp); row.append(Gtk.Label(label="s"))
            self.tr_spins[key] = sp
            c.append(row)
        c.append(self.grid([self.tile("󰘖", "Auf alle Schnitte", self.trans_all,
                                      "Diesen Übergang (Art und Dauer vom Anfang) zwischen alle Stücke dieser Spur setzen")], cols=1))
        c.append(self.note("T setzt „Weich“ am Schnitt, der dem Abspielkopf am nächsten ist. Bei Übergängen laufen das "
                           "alte und das neue Stück kurz gleichzeitig, der Ton blendet mit über."))

    def set_trans(self, key, typ):
        it = self.sel
        if self._trlock or not it:
            return
        cur = (it.get(key) or {}).get("type", "none")
        if cur == typ:
            return
        self.save_undo("Übergang" if key == "tin" else "Ausblenden")
        self._tf_undo = None
        if typ == "none":
            it.pop(key, None)
        else:
            d = (it.get(key) or {}).get("d") or (TRANS[typ][1] if key == "tin" else FADES[FADE_OF[typ]][1])
            it[key] = {"type": typ, "d": d}
        self.dirty = True
        self.sync_trans_ui()
        self.refresh_stage()

    def set_trans_d(self, key, d):
        it = self.sel
        if not it or not it.get(key) or abs(it[key]["d"] - d) < 1e-6:
            return
        if self._tf_undo != (it["id"], key + "_d"):
            self.save_undo("Übergang: Dauer")
            self._tf_undo = (it["id"], key + "_d")
        if self._tf_timer:
            GLib.source_remove(self._tf_timer)
        self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        it[key] = {**it[key], "d": d}
        self.dirty = True
        self.refresh_stage()

    def sync_trans_ui(self):
        if not hasattr(self, "tr_btns"):
            return
        it = self.sel
        links = self.links() if it else {}
        lk = links.get(it["id"], {}) if it else {}
        self._trlock = True
        for key in ("tin", "tout"):
            t = (it.get(key) or {}).get("type", "none") if it else "none"
            if t in self.tr_btns[key]:
                self.tr_btns[key][t].set_active(True)
            self.tr_spins[key].set_value((it.get(key) or {}).get("d", TRANS["soft"][1]) if it else 0.8)
            self.tr_spins[key].set_sensitive(bool(it and it.get(key)))
            self.tr_btns[key]["_grid"].set_sensitive(bool(it))
        if it and key == "tout" and lk.get("out"):
            self.tr_btns["tout"]["_grid"].set_sensitive(False)
        self._trlock = False
        if not it:
            for key in ("tin", "tout"):
                self.tr_btns[key]["_lbl"].set_label("Erst ein Stück anklicken.")
            return
        prev_adj = any(o["lane"] == it["lane"] and abs(o["pos"] + self.length(o) - it["pos"]) < 1e-3 for o in self.items)
        if lk.get("in"):
            self.tr_btns["tin"]["_lbl"].set_label(f"Übergang vom vorigen Stück · {fmt(lk['in'][1])}")
        elif prev_adj and not self.full_frame(it):
            self.tr_btns["tin"]["_lbl"].set_label("Davor liegt ein Stück, aber dieses ist verkleinert/verschoben – es blendet sich ein.")
        elif prev_adj:
            self.tr_btns["tin"]["_lbl"].set_label("Vom vorigen Stück: eine Art wählen.")
        else:
            self.tr_btns["tin"]["_lbl"].set_label("Nichts direkt davor: die Art wirkt als Einblenden (aus Schwarz, Weiß oder Unschärfe).")
        self.tr_btns["tout"]["_lbl"].set_label("Übergang ins nächste Stück: das nächste anklicken und dort unter „Anfang“ wählen."
                                               if lk.get("out") else "Ausblenden zum Schluss des Stücks.")

    def trans_nearest(self):
        """T: „Weich“ am Schnitt, der dem Abspielkopf am nächsten liegt."""
        cands = [b for b in self.items if self.full_frame(b) and any(
            a["lane"] == b["lane"] and a is not b and abs(a["pos"] + self.length(a) - b["pos"]) < 1e-3 and self.full_frame(a)
            for a in self.items)]
        if not cands:
            return self.tab.notify("Kein Schnitt zwischen zwei Stücken gefunden.")
        b = min(cands, key=lambda i: abs(i["pos"] - self.playhead))
        self.save_undo("Übergang")
        b["tin"] = {"type": "soft", "d": TRANS["soft"][1]}
        self.dirty = True
        self.select(b)
        self.refresh_stage()
        self.tab.notify(f"Übergang „Weich“ bei {fmt(b['pos'])}.")

    def trans_all(self):
        it = self.sel
        if not it or not it.get("tin") or it["tin"]["type"] not in TRANS:
            return self.tab.notify("Erst bei diesem Stück unter „Anfang“ einen Übergang wählen.")
        self.save_undo("Übergang für alle Schnitte")
        n = 0
        its = sorted((i for i in self.items if i["lane"] == it["lane"]), key=lambda i: i["pos"])
        for a, b in zip(its, its[1:]):
            if abs(a["pos"] + self.length(a) - b["pos"]) < 1e-3 and self.full_frame(a) and self.full_frame(b):
                b["tin"] = dict(it["tin"])
                n += 1
        self.dirty = True
        self.refresh_stage()
        self.tab.notify(f"„{TRANS[it['tin']['type']][0]}“ an {n} Schnitten.")

    # ----- Tempo, Rückwärts, Zeitlupe, Bewegungsunschärfe, Standbild
    def build_tempo_card(self, p):
        c = self.card(p, "Tempo & Zeit")
        self.tempo = {"speed": 0.5, "ramp": None, "rev": False, "smooth": True, "blur": 0}
        self.tempo_btns = {}
        tiles, group = [], None
        for key, icon, name, tip in (("1", "1×", "Normal", "Tempo bleibt (z. B. nur rückwärts oder nur Unschärfe)"),
                                     ("0.25", "¼×", "Zeitlupe", "Viermal langsamer"), ("0.5", "½×", "Halb", "Halb so schnell"),
                                     ("2", "2×", "Doppelt", "Doppelt so schnell"), ("4", "4×", "Zeitraffer", "Viermal so schnell"),
                                     ("slowdown", "󰾆", RAMPS["slowdown"][0], "Rampe: erst 3×, gleitet in 0,35× Zeitlupe"),
                                     ("midslow", "󰾅", RAMPS["midslow"][0], "Rampe: normal, in der Mitte 0,3× Zeitlupe, wieder normal"),
                                     ("midfast", "󰓅", RAMPS["midfast"][0], "Rampe: normal, in der Mitte 4×, wieder normal")):
            b = self.tile(icon, name, lambda btn, key=key: btn.get_active() and self._tempo_pick(key), tip, toggle=True,
                          active=key == "0.5", group=group)
            group = group or b
            self.tempo_btns[key] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=4))
        row = Gtk.Box(spacing=8)
        l = Gtk.Label(label="Genau", xalign=0)
        l.add_css_class("note")
        self.speed_spin = Gtk.SpinButton.new_with_range(0.1, 10, 0.05)
        self.speed_spin.set_digits(2)
        self.speed_spin.set_value(0.5)
        self.speed_spin.add_css_class("pb")
        self.speed_spin.connect("value-changed", lambda sp: self._tempo_spin(sp.get_value()))
        row.append(l); row.append(self.speed_spin); row.append(Gtk.Label(label="× Tempo"))
        c.append(row)
        self.rev_btn = self.tile("󰑓", "Rückwärts", lambda b: self._tempo_set("rev", b.get_active()), "Stück rückwärts abspielen",
                                 toggle=True)
        self.smooth_btn = self.tile("󰘖", "Flüssig", lambda b: self._tempo_set("smooth", b.get_active()),
                                    "Zeitlupe mit berechneten Zwischenbildern statt doppelten Bildern", toggle=True, active=True)
        c.append(self.grid([self.rev_btn, self.smooth_btn], cols=2))
        bl = Gtk.Label(label="Bewegungsunschärfe", xalign=0)
        bl.add_css_class("note")
        c.append(bl)
        tiles, group = [], None
        self.blur_btns = {}
        for val, name, tip in ((0, "Aus", "Scharf wie aufgenommen"),
                               (1, "Leicht", "Wie eine Kamera mit 180°-Verschluss: natürliche Bewegung"),
                               (2, "Stark", "Langer Verschluss (360°): deutliche Wischspuren")):
            b = self.tile(("󰗘", "󰗗", "󰗖")[val], name, lambda btn, val=val: btn.get_active() and self._tempo_set("blur", val),
                          tip, toggle=True, active=val == 0, group=group)
            group = group or b
            self.blur_btns[val] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=3))
        self.tempo_lbl = self.note("")
        c.append(self.tempo_lbl)
        self.tempo_bar = Gtk.ProgressBar(visible=False)
        self.tempo_bar.add_css_class("pb")
        c.append(self.tempo_bar)
        self.tempo_apply_btn = self.button("󰐊  Anwenden", self.apply_tempo, "Neuen Clip im Hintergrund berechnen und "
                                           "das Stück damit ersetzen (Strg+Z holt das alte zurück)", small=False)
        self.tempo_apply_btn.add_css_class("cut-go")
        c.append(self.tempo_apply_btn)
        self.tempo_grid = self.grid([
            self.tile("󰏤", "Standbild", self.freeze_frame, "Bild am Abspielkopf 2 s lang anhalten (das Danach rückt nach hinten)"),
            self.tile(I["restore"], "Original", self.tempo_original, "Tempo-Änderungen rückgängig: wieder der Originalclip")],
            cols=2)
        c.append(self.tempo_grid)
        self._tempo_busy = False
        self._tlock = False

    def _tempo_pick(self, key):
        if key in RAMPS:
            self.tempo.update(ramp=key)
        else:
            self.tempo.update(ramp=None, speed=float(key))
            self._tlock = True
            self.speed_spin.set_value(float(key))
            self._tlock = False
        self.sync_tempo_ui()

    def _tempo_spin(self, v):
        if self._tlock:
            return
        self.tempo.update(ramp=None, speed=round(v, 3))
        key = next((k for k in ("1", "0.25", "0.5", "2", "4") if abs(float(k) - v) < 1e-6), None)
        if key:
            self.tempo_btns[key].set_active(True)
        else:
            for b in self.tempo_btns.values():
                if b.get_active():
                    b.set_active(False)
        self.sync_tempo_ui()

    def _tempo_set(self, k, v):
        self.tempo[k] = v
        self.sync_tempo_ui()

    def sync_tempo_ui(self):
        if not hasattr(self, "tempo_lbl"):
            return
        it = self.sel
        ok = bool(it) and self.has_v(it) and not self.sources[it["src"]].get("img")
        self.tempo_apply_btn.set_sensitive(ok and not self._tempo_busy)
        self.tempo_grid.set_sensitive(ok and not self._tempo_busy)
        self.speed_spin.set_sensitive(not self.tempo["ramp"])
        if self._tempo_busy:
            return
        if not ok:
            self.tempo_lbl.set_label("Erst ein Video-Stück anklicken.")
            return
        rc = self.tempo
        pieces, new = tempo_pieces(it["s"], it["e"], rc)
        what = RAMPS[rc["ramp"]][0] if rc["ramp"] else f"{rc['speed']:g}×"
        extra = [x for x, on in (("rückwärts", rc["rev"]), ("Unschärfe", rc["blur"])) if on]
        heavy = rc["blur"] or (rc["smooth"] and any(p["v"] < 1 for p in pieces))
        c = self.sources[it["src"]]
        derived = c.get("derived")
        self.tempo_lbl.set_label(f"{what}" + (" · " + ", ".join(extra) if extra else "") +
                                 f" → neue Länge {fmt(new)} (jetzt {fmt(self.length(it))})" +
                                 (" · berechnet Zwischenbilder, kann einige Minuten dauern" if heavy else "") +
                                 (f"\nDieses Stück ist schon verändert ({derived['label']}); Anwenden wirkt zusätzlich."
                                  if derived else ""))

    def apply_tempo(self):
        it = self.sel
        if not it or self._tempo_busy:
            return
        c = self.sources[it["src"]]
        if not self.has_v(it) or c.get("img"):
            return self.tab.notify("Tempo geht nur für Videos.")
        rc = dict(self.tempo)
        if not rc["ramp"] and abs(rc["speed"] - 1) < 1e-6 and not rc["rev"] and not rc["blur"]:
            return self.tab.notify("Nichts zu ändern: Tempo, Rückwärts oder Unschärfe wählen.")
        F = self.out_fps()
        short = min(self.out_size())
        job = {"id": it["id"], "token": self.load_token, "s": it["s"], "e": it["e"], "src": it["src"]}
        self._tempo_busy = True
        self.tempo_bar.set_fraction(0)
        self.tempo_bar.set_visible(True)
        self.tempo_lbl.set_label("Neuer Clip wird berechnet … du kannst weiterschneiden.")
        self.sync_tempo_ui()
        cc = {k: c.get(k) for k in ("path", "w", "h", "bits", "hdr", "has_audio", "fps")}
        ref = weakref.ref(self)

        def prog(f):
            GLib.idle_add(lambda: (ref() and ref()._tempo_progress(f), False)[-1])

        def work():
            try:
                out, pieces = tempo_bake(cc, job["s"], job["e"], rc, F, short, prog)
                err = None
            except Exception as e:
                out, pieces, err = None, None, str(e)
            GLib.idle_add(lambda: (ref() and ref()._tempo_done(job, rc, out, pieces, err), False)[-1])
        threading.Thread(target=work, daemon=True).start()

    def _tempo_progress(self, f):
        if self._tempo_busy:
            self.tempo_bar.set_fraction(min(0.99, f))
            self.tempo_lbl.set_label(f"Neuer Clip wird berechnet … {int(f * 100)} % – du kannst weiterschneiden.")

    def _tempo_done(self, job, rc, out, pieces, err):
        self._tempo_busy = False
        self.tempo_bar.set_visible(False)
        self.sync_tempo_ui()
        if err or not out:
            return self.tab.notify("Tempo ging nicht: " + (err or "?"))
        it = next((i for i in self.items if i["id"] == job["id"]), None)
        if job["token"] != self.load_token or it is None or it["src"] != job["src"]:
            return self.tab.notify("Neuer Clip fertig, aber das Stück gibt es nicht mehr.")
        old_c = self.sources[it["src"]]
        nc = self.probe(out)
        label = RAMPS[rc["ramp"]][0] if rc["ramp"] else f"{rc['speed']:g}×"
        label += (" rückwärts" if rc["rev"] else "") + (" · Unschärfe" if rc["blur"] else "")
        root = (old_c.get("derived") or {}).get("root") or {"path": old_c["path"], "s": job["s"], "e": job["e"]}
        nc["derived"] = {"label": label, "root": root}
        self.save_undo("Tempo: " + label)
        self.sources.append(nc)
        si = len(self.sources) - 1
        self.setup_play(nc, self.load_token)
        old_len = self.length(it)
        if it.get("kf"):                                  # Keyframes in die neue Zeit umrechnen
            kf = {}
            for k, pts in it["kf"].items():
                m = sorted([tempo_map(pieces, rc["rev"], t), v] for t, v in pts if tempo_map(pieces, rc["rev"], t) is not None)
                if m:
                    kf[k] = [[round(t, 4), v] for t, v in m]
            if kf:
                it["kf"] = kf
            else:
                it.pop("kf")
        it["src"], it["s"], it["e"] = si, 0.0, nc["dur"]
        self.ripple_lane(it, old_len)
        self.mark_dirty()
        self.after_edit()
        self.sync_players(self.playhead, force=True)
        threading.Thread(target=self.make_strips, args=(nc, self.load_token), daemon=True).start()
        self.refresh_clips()
        self.tab.notify(f"Tempo angewendet: {label} · neue Länge {fmt(self.length(it))}")

    def src_label(self, c, it=None):
        """Name für Zeitleiste/Inspektor: berechnete Clips heißen wie ihr Original."""
        if c.get("text"):
            it = it or next((i for i in self.items if self.sources[i["src"]] is c), None)
            kind = ((it or {}).get("txt") or {}).get("shape")
            if kind:
                return "Form: " + cutedit.SHAPES[kind][0]
            return "T · " + ((it or {}).get("txt", {}).get("text", "Text").splitlines() or ["Text"])[0][:40]
        if c.get("freeze"):
            return "Standbild"
        d = c.get("derived")
        if d:
            return f"{os.path.basename(d['root']['path'])} · {d['label']}"
        return os.path.basename(c["path"])

    def ripple_lane(self, it, old_len):
        """Länge eines Stücks hat sich geändert: alles danach auf seiner Spur rückt mit."""
        d = self.length(it) - old_len
        end_old = it["pos"] + old_len
        for o in self.items:
            if o is not it and o["lane"] == it["lane"] and o["pos"] >= end_old - 1e-6:
                o["pos"] = max(0.0, o["pos"] + d)

    def tempo_original(self):
        it = self.sel
        c = self.sources[it["src"]] if it else None
        root = (c.get("derived") or {}).get("root") if c else None
        if not root:
            return self.tab.notify("Dieses Stück ist schon das Original.")
        si = next((i for i, x in enumerate(self.sources) if x["path"] == root["path"] and not x.get("derived")), None)
        self.save_undo("Tempo: Original")
        if si is None:
            nc = self.probe(root["path"])
            self.sources.append(nc)
            si = len(self.sources) - 1
            self.setup_play(nc, self.load_token)
            threading.Thread(target=self.make_strips, args=(nc, self.load_token), daemon=True).start()
        old_len = self.length(it)
        had = bool(it.pop("kf", None))
        it["src"], it["s"], it["e"] = si, root["s"], root["e"]
        self.ripple_lane(it, old_len)
        self.mark_dirty()
        self.after_edit()
        self.sync_players(self.playhead, force=True)
        self.refresh_clips()
        self.tab.notify("Wieder der Originalclip." + (" Die Keyframes wurden entfernt." if had else ""))

    def freeze_frame(self, length=2.0):
        """Standbild: das Bild am Abspielkopf als eigenes Stück einfügen, das Danach rückt nach hinten."""
        it = self._under_playhead()
        if it is None or not self.has_v(it) or self.sources[it["src"]].get("img"):
            return self.tab.notify("Abspielkopf auf ein Video-Stück stellen.")
        c = self.sources[it["src"]]
        local = it["s"] + (self.playhead - it["pos"])
        os.makedirs(IMG_DIR, exist_ok=True)
        png = os.path.join(IMG_DIR, "standbild-" + hashlib.md5(f"{c['path']}:{local:.3f}".encode()).hexdigest()[:12] + ".png")
        vf = ["-vf", TONEMAP + ",format=rgb24"] if c.get("hdr") else []
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{local:.3f}", "-i", c["path"], "-frames:v", "1"] + vf + [png],
                           capture_output=True)
        nc = self.probe_image(png) if r.returncode == 0 else None
        if not nc:
            return self.tab.notify("Standbild ging nicht.")
        nc["freeze"] = True
        nc["path"] = png
        self.save_undo("Standbild")
        T = self.playhead
        if self.split_item(it, T) is None and it["pos"] < T:   # zu nah am Ende: Standbild dahinter
            T = it["pos"] + self.length(it)
        for o in self.items:                              # Platz schaffen
            if o["lane"] == it["lane"] and o["pos"] >= T - 1e-6:
                o["pos"] += length
        self.sources.append(nc)
        si = len(self.sources) - 1
        fr = self.new_item(si, 0.0, length, T, it["lane"])
        tf = {k: v for k, v in tf_at(it, T).items() if TF_DEFAULT.get(k) != v}   # Bild-im-Bild bleibt, wo es war
        if tf:
            fr["tf"] = tf
        self.sel = fr
        self.mark_dirty()
        self.after_edit()
        threading.Thread(target=self.make_strips, args=(nc, self.load_token), daemon=True).start()
        self.tab.notify(f"Standbild {fmt(length, False)} eingefügt.")

    def _tf_slider(self, key, label, lo, hi, step, form, mul):
        row = Gtk.Box(spacing=8)
        l = Gtk.Label(label=label, xalign=0, width_chars=11)
        l.add_css_class("note")
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_hexpand(True)
        sc.set_draw_value(True)
        sc.set_value_pos(Gtk.PositionType.RIGHT)
        sc.set_format_value_func(lambda s_, v, form=form: form.format(v))
        sc.add_css_class("pb")
        if key in ("x", "y", "rot"):
            sc.add_mark(0, Gtk.PositionType.BOTTOM, None)
        if key == "scale":
            sc.add_mark(100, Gtk.PositionType.BOTTOM, None)
        sc.connect("value-changed", lambda s_, key=key, mul=mul: self._tflock or self.set_tf(key, s_.get_value() / mul))
        dbl = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)      # Doppelklick = Ausgangswert
        dbl.connect("pressed", lambda g, n, *_, key=key: n == 2 and self.set_tf(key, TF_DEFAULT[key], sync=True))
        sc.add_controller(dbl)
        self.tf_scales[key] = (sc, mul)
        row.append(l)
        row.append(sc)
        if key in ANIM:
            kb = Gtk.Button(label="◇", valign=Gtk.Align.CENTER, tooltip_text="Keyframe hier setzen/entfernen. "
                            "Ab dem ersten Keyframe wird der Wert animiert: Regler an anderer Stelle bewegen = neuer Keyframe")
            kb.add_css_class("pb"); kb.add_css_class("small"); kb.add_css_class("kf-btn")
            kb.connect("clicked", lambda *_, key=key: self.toggle_key(key))
            self.kf_btns[key] = kb
            row.append(kb)
        return row

    def sync_tf_ui(self):
        if not hasattr(self, "tf_scales"):
            return
        it = self.sel
        ok = bool(it) and self.has_v(it)
        for w in (self.tf_grid, self.tf_box, self.crop_box, self.kf_grid):
            w.set_sensitive(ok)
        for b in self.fit_btns.values():
            b.set_sensitive(ok)
        if not it:
            self.tf_lbl.set_label("Erst ein Stück in der Zeitleiste anklicken.")
        elif not ok:
            self.tf_lbl.set_label("Nur Ton – hat kein Bild.")
        else:
            c = self.sources[it["src"]]
            kind = ("Sticker" if c.get("alpha") else "Bild") if c.get("img") else "Video"
            self.tf_lbl.set_label(f"{kind}: {self.src_label(c)} · Spur {self.lane_name(it['lane'])}"
                                  + ("" if tf_identity(it) else " · verändert"))
        t = tf_at(it, self.playhead) if ok else TF_DEFAULT
        kf = (it.get("kf") or {}) if ok else {}
        tol = 0.5 / max(1.0, self.fps)
        ts = self.t_src(it) if ok else 0
        for key, kb in self.kf_btns.items():
            on = any(abs(p[0] - ts) <= tol for p in kf.get(key, []))
            kb.set_label("◆" if on else "◇")
            (kb.add_css_class if key in kf else kb.remove_css_class)("kf-on")
        names = {"x": "Position", "y": "Position", "scale": "Größe", "rot": "Drehung", "op": "Deckkraft"}
        anim = sorted({names[k] for k in kf}, key=list(names.values()).index)
        self.kf_lbl.set_label(("Animiert: " + ", ".join(anim) + f" · {len(self.kf_times(it))} Keyframes") if anim else
                              "Keine Animation. ◇ neben einem Regler setzt an der Abspielposition einen Keyframe; "
                              "an anderer Stelle den Regler bewegen setzt den nächsten – dazwischen wird weich übergeblendet.")
        self._tflock = True
        for key, (sc, mul) in self.tf_scales.items():
            sc.set_value(t[key] * mul)
        self.fit_btns[t["fit"]].set_active(True)
        self._tflock = False

    def set_tf(self, key, val, sync=False):
        """Ein Wert der Transformation; ein Undo-Schritt je Regler-Zug (Pause > 0,8 s = neuer Schritt)."""
        it = self.sel
        if not it or not self.has_v(it):
            return
        if tf_at(it, self.playhead)[key] == val:
            return
        if self._tf_undo != (it["id"], key):
            self.save_undo("Ebene: " + self.TF_LABEL.get(key, key))
            self._tf_undo = (it["id"], key)
        if self._tf_timer:
            GLib.source_remove(self._tf_timer)
        self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        self.put_values(it, {key: val})
        if sync or key in ("fit", "flip"):
            self.sync_tf_ui()

    def t_src(self, it):
        return it["s"] + (self.playhead - it["pos"])

    def put_values(self, it, vals):
        """Werte setzen: animierte (mit Keyframes) als Keyframe an der Abspielposition, die übrigen fest."""
        kf = dict(it.get("kf") or {})
        static = {}
        tol = 0.5 / max(1.0, self.fps)
        ts = round(self.t_src(it), 4)
        for k, v in vals.items():
            if k in kf:
                pts = [p for p in kf[k] if abs(p[0] - ts) > tol] + [[ts, v]]
                kf[k] = sorted(pts)
            else:
                static[k] = v
        if kf != (it.get("kf") or {}):
            it["kf"] = kf
        self._set_tf_dict(it, {**(it.get("tf") or {}), **static})

    def toggle_key(self, key):
        """◇/◆ neben einem Regler: Keyframe hier setzen bzw. entfernen (der erste schaltet die Animation ein)."""
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst ein Stück mit Bild anklicken.")
        if not (it["pos"] <= self.playhead <= it["pos"] + self.length(it)):
            return self.tab.notify("Abspielkopf in das Stück stellen – dort entsteht der Keyframe.")
        kf = dict(it.get("kf") or {})
        tol = 0.5 / max(1.0, self.fps)
        ts = round(self.t_src(it), 4)
        cur = tf_at(it, self.playhead)[key]
        pts = list(kf.get(key, []))
        hit = [p for p in pts if abs(p[0] - ts) <= tol]
        self.save_undo("Keyframe entfernen" if hit else "Keyframe setzen")
        self._tf_undo = None
        if hit:
            pts = [p for p in pts if p not in hit]
        else:
            pts = sorted(pts + [[ts, cur]])
        if pts:
            kf[key] = pts
        else:
            kf.pop(key, None)                            # letzter weg: Wert bleibt fest stehen
            it["tf"] = {**(it.get("tf") or {}), key: cur}
        if kf:
            it["kf"] = kf
        else:
            it.pop("kf", None)
        self._set_tf_dict(it, dict(it.get("tf") or {}))
        self.sync_tf_ui()

    def kf_times(self, it):
        """Projektzeiten aller Keyframes eines Stücks (innerhalb des Stücks)."""
        out = set()
        for pts in (it.get("kf") or {}).values():
            for t, _v in pts:
                if it["s"] - 1e-6 <= t <= it["e"] + 1e-6:
                    out.add(round(it["pos"] + t - it["s"], 4))
        return sorted(out)

    def jump_kf(self, d):
        it = self.sel
        ts = self.kf_times(it) if it else []
        if not ts:
            return self.tab.notify("Das markierte Stück hat keine Keyframes.")
        self.stop()
        nxt = [t for t in ts if (t > self.playhead + 1e-3 if d > 0 else t < self.playhead - 1e-3)]
        if nxt:
            self.seek(nxt[0] if d > 0 else nxt[-1])
            self.keep_playhead_visible()

    def clear_anim(self):
        it = self.sel
        if not it or not it.get("kf"):
            return self.tab.notify("Das markierte Stück hat keine Keyframes.")
        self.save_undo("Animation entfernen")
        cur = tf_at(it, self.playhead)
        it.pop("kf")
        self._set_tf_dict(it, {**(it.get("tf") or {}), **{k: cur[k] for k in ANIM}})
        self.sync_tf_ui()

    def ken_burns(self):
        """Langsam ranzoomen über das ganze Stück (100 % → 115 %, leicht zur Mitte) – gut für Fotos."""
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst ein Stück mit Bild anklicken.")
        self.save_undo("Langsam ranzoomen")
        s0 = tf_of(it)["scale"]
        it["kf"] = {**(it.get("kf") or {}), "scale": [[round(it["s"], 4), s0], [round(it["e"], 4), round(s0 * 1.15, 4)]]}
        self._set_tf_dict(it, dict(it.get("tf") or {}))
        self.sync_tf_ui()

    def _tf_idle(self):
        self._tf_undo = self._tf_timer = None
        return False

    def _set_tf_dict(self, it, tf):
        """Neues Dict statt Ändern: Teilstücke und der Verlauf teilen sich sonst dieselbe Transformation."""
        tf = {k: v for k, v in tf.items() if TF_DEFAULT.get(k) != v}
        if tf:
            it["tf"] = tf
        else:
            it.pop("tf", None)
        self.dirty = True
        self.refresh_stage()

    def tf_apply(self, tf, label):
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst ein Stück mit Bild anklicken.")
        self.save_undo("Ebene: " + label)
        self._tf_undo = None
        it.pop("kf", None)
        self._set_tf_dict(it, tf)
        self.sync_tf_ui()

    def pip(self, sx, sy):
        """Bild-im-Bild in eine Ecke: 35 % groß, ganz sichtbar, 4 % Abstand zum Rand."""
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst das Video anklicken, das klein in die Ecke soll.")
        c = self.sources[it["src"]]
        W, H = self.out_size()
        t = TF_DEFAULT | {"scale": 0.35, "fit": "fit"}
        _cx, _cy, cw, ch, *_ = layer_geom(c["w"] / c["h"] if c.get("h") else 16 / 9, t, W, H, self.proj["fill"])
        m = 0.04
        self.tf_apply({"scale": 0.35, "fit": "fit", "x": round(sx * (0.5 - cw / W / 2 - m), 4),
                       "y": round(sy * (0.5 - ch / H / 2 - m * W / H), 4)}, "Bild-im-Bild")

    def refresh_stage(self):
        self._stage_key = None
        self.sync_players(self.playhead)
        self.picture.queue_draw()
        self.timeline.queue_draw()

    def _layer_at(self, x, y):
        """Oberstes sichtbares Stück unter dem Zeiger in der Vorschau (Drehung grob übergangen)."""
        W, H = self.picture.get_width(), self.picture.get_height()
        T = self.playhead
        vids = sorted((i for i in self.items if i["pos"] <= T < i["pos"] + self.length(i)
                       and self.shown(i) and not self.locked(i)), key=lambda i: i["lane"])
        for it in vids:
            c = self.sources[it["src"]]
            cx, cy, cw, ch, *_ = layer_geom(c["w"] / c["h"] if c.get("h") else 16 / 9, tf_at(it, T), W, H, self.proj["fill"])
            if abs(x - cx) <= cw / 2 and abs(y - cy) <= ch / 2:
                return it
        return vids[0] if vids else None

    def stage_drag_begin(self, g, x, y):
        self._sdrag = None
        T = self.playhead
        m = self.cur_mask()
        if m is not None:
            W, H = self.picture.get_width(), self.picture.get_height()
            bx = mask_box(m, self.sel, T)
            if abs(x / W - bx[0]) <= bx[2] / 2 + 0.02 and abs(y / H - bx[1]) <= bx[3] / 2 + 0.02:
                self._sdrag = {"mask": m, "x0": x, "y0": y, "orig": json.loads(json.dumps(m)), "undo": False}
                return
        sel = self.sel
        if not (sel and sel["pos"] <= T < sel["pos"] + self.length(sel) and self.has_v(sel)):
            sel = self._layer_at(x, y)
            if sel is None:
                return
            self.select(sel)
        t = tf_at(sel, self.playhead)
        self._sdrag = {"it": sel, "x": t["x"], "y": t["y"], "undo": False}

    def stage_drag_update(self, g, dx, dy):
        d = self._sdrag
        if d and "mask" in d:
            if abs(dx) < 3 and abs(dy) < 3 and not d["undo"]:
                return
            if not d["undo"]:
                d["undo"] = True
                self.save_undo("Fläche verschieben")
                d["mask"] = self.cur_mask()
            W, H = self.picture.get_width(), self.picture.get_height()
            ddx, ddy = dx / max(1, W), dy / max(1, H)
            o, m = d["orig"], d["mask"]
            if o.get("track"):
                m["track"] = [[p[0], p[1] + ddx, p[2] + ddy, p[3], p[4]] for p in o["track"]]
            else:
                m["box"] = [o["box"][0] + ddx, o["box"][1] + ddy, o["box"][2], o["box"][3]]
            self.dirty = True
            self.picture.queue_draw()
            return
        if not d or (abs(dx) < 3 and abs(dy) < 3 and not d["undo"]):
            return
        if not d["undo"]:
            d["undo"] = True
            self.save_undo("Ebene: Position")
            self._tf_undo = None
        W, H = self.picture.get_width(), self.picture.get_height()
        x, y = d["x"] + dx / max(1, W), d["y"] + dy / max(1, H)
        if self.magnet:                                  # an der Mitte einrasten
            x = 0.0 if abs(x) < 0.015 else x
            y = 0.0 if abs(y) < 0.015 else y
        it = d["it"]
        self.put_values(it, {"x": round(x, 4), "y": round(y, 4)})
        self.sync_tf_ui()

    def stage_scroll(self, ctrl, dx, dy):
        if not (ctrl.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK) or not self.sel:
            return False
        m = self.cur_mask()
        if m is not None:                                  # Fläche größer/kleiner
            f = 0.93 if dy > 0 else 1 / 0.93
            if self._tf_undo != ("mask", m["id"]):
                self.save_undo("Fläche: Größe")
                self._tf_undo = ("mask", m["id"])
                m = self.cur_mask()
            if m.get("track"):
                m["track"] = [[p[0], p[1], p[2], min(1.0, p[3] * f), min(1.0, p[4] * f)] for p in m["track"]]
            else:
                m["box"] = [m["box"][0], m["box"][1], min(1.0, m["box"][2] * f), min(1.0, m["box"][3] * f)]
            self.dirty = True
            self.picture.queue_draw()
            return True
        s_ = tf_at(self.sel, self.playhead)["scale"] * (0.93 if dy > 0 else 1 / 0.93)
        self.set_tf("scale", round(max(0.05, min(4.0, s_)), 3), sync=True)
        return True

    # ================= Look (Farbprofil) =================
    def _own_looks(self):
        try:
            import settings_menu
            return dict(settings_menu.get("cutter_looks", {}) or {})
        except Exception:
            return {}

    def build_look_card(self, side):
        c = self.card(side, "Look")
        self.look_box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                                    column_spacing=4, row_spacing=4, homogeneous=True)
        c.append(self.look_box)
        self.look_scales = {}
        for key, name, lo, hi, neutral in grade.SLIDERS:
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, (hi - lo) / 100)
            sc.set_value(neutral)
            sc.set_hexpand(True); sc.add_css_class("pb")
            sc.add_mark(neutral, Gtk.PositionType.BOTTOM, None)
            sc.connect("value-changed", lambda s, key=key: self._look_set(key, s.get_value()))
            if key == "grain":
                sc.set_tooltip_text("Filmkorn – nur im Export zu sehen")
            row = Gtk.Box(spacing=6)
            l = Gtk.Label(label=name, xalign=0, width_chars=10)
            l.add_css_class("key")
            row.append(l); row.append(sc)
            c.append(row)
            self.look_scales[key] = sc
        self.bars_btn = self.toggle("󰹑  Kinobalken 2.39:1", False, "Schwarze Balken oben und unten wie im Kino",
                                    lambda b: self._look_set("bars", b.get_active()))
        c.append(self.bars_btn)
        c.append(self.button("󰆓  Als eigenen Look speichern", self.save_look, "Regler als Profil merken"))
        self.refresh_looks()
        # LUT
        c = self.card(side, "LUT (.cube)")
        self.lut_lbl = self.note("")
        c.append(self.lut_lbl)
        self.lut_box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=2,
                                   column_spacing=4, row_spacing=4, homogeneous=True)
        c.append(self.lut_box)
        row = Gtk.Box(spacing=6)
        l = Gtk.Label(label="Stärke", xalign=0, width_chars=10)
        l.add_css_class("key")
        self.lut_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.01)
        self.lut_scale.set_hexpand(True); self.lut_scale.add_css_class("pb")
        self.lut_scale.set_value(1.0)
        self.lut_scale.connect("value-changed", lambda sc: self._look_set("lut_mix", round(sc.get_value(), 3)))
        row.append(l); row.append(self.lut_scale)
        c.append(row)
        c.append(self.grid([self.tile("󰈔", "LUT laden", self.pick_lut, "Eine .cube-Datei (3D-LUT) auswählen – "
                                      "z. B. Film-Emulation oder Kamera-Profil"),
                            self.tile("󰜺", "Keine", lambda: self.set_lut(None), "LUT ausschalten")], cols=2))
        c.append(self.note("Die Vorschau zeigt die LUT angenähert, der Export wendet sie exakt an. Danach wirken die "
                           "Regler oben zusätzlich."))
        self.refresh_luts()
        # Farbe angleichen
        c = self.card(side, "Farbe angleichen")
        self.cc_lbl = self.note("")
        c.append(self.cc_lbl)
        self.cc_model = Gtk.StringList()
        self.cc_drop = Gtk.DropDown(model=self.cc_model)
        self.cc_drop.add_css_class("pb")
        c.append(self.cc_drop)
        c.append(self.grid([self.tile("󰏘", "Angleichen", self.match_color,
                                      "Farben und Helligkeit des markierten Stücks an den gewählten Clip anpassen"),
                            self.tile(I["restore"], "Zurück", self.clear_match, "Angleichen beim markierten Stück aufheben")],
                           cols=2))
        self._cc_srcs = []

    def refresh_looks(self):
        while (ch_ := self.look_box.get_first_child()):
            self.look_box.remove(ch_)
        own = self._own_looks()
        for name in list(grade.PRESETS) + list(own):
            b = self.button(name, lambda n=name: self.apply_look(n), "Look anwenden")
            if name in own:
                b.set_tooltip_text("Eigener Look · Rechtsklick: löschen")
                rc = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
                rc.connect("pressed", lambda *_, n=name: self.delete_look(n))
                b.add_controller(rc)
            self.look_box.append(b)

    def apply_look(self, name):
        own = self._own_looks()
        self.set_look(grade.look(own[name] if name in own else name))
        if self.items:
            self.mark_dirty(undoable=False)

    def set_look(self, g):
        self.grade = grade.NEUTRAL | g
        self._glock = True
        for key, sc in self.look_scales.items():
            sc.set_value(self.grade[key])
        self.bars_btn.set_active(self.grade["bars"])
        if hasattr(self, "lut_scale"):
            self.lut_scale.set_value(self.grade.get("lut_mix", 1.0))
        self._glock = False
        if hasattr(self, "lut_lbl"):
            self.refresh_luts()
        self.picture.set_grade(self.grade)
        if self.fs:
            self.fs.pic.set_grade(self.grade)

    def _look_set(self, key, val):
        if self._glock:
            return
        self.grade = self.grade | {key: val}
        self.picture.set_grade(self.grade)
        if self.fs:
            self.fs.pic.set_grade(self.grade)
        if self.items:
            self.mark_dirty(undoable=False)

    # ----- LUTs
    def refresh_luts(self):
        while (w := self.lut_box.get_first_child()):
            self.lut_box.remove(w)
        try:
            files = sorted(f for f in os.listdir(grade.LUT_DIR) if f.lower().endswith(".cube"))
        except OSError:
            files = []
        cur = self.grade.get("lut")
        for f in files:
            path = os.path.join(grade.LUT_DIR, f)
            b = self.button(("󰄬 " if path == cur else "") + os.path.splitext(f)[0][:22], lambda p=path: self.set_lut(p),
                            "LUT anwenden · Rechtsklick: entfernen")
            rc = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
            rc.connect("pressed", lambda *_, p=path: self.delete_lut(p))
            b.add_controller(rc)
            self.lut_box.append(b)
        self.lut_lbl.set_label(f"Aktiv: {os.path.splitext(os.path.basename(cur))[0]}" if cur else
                               ("Keine LUT aktiv." if files else "Noch keine LUT geladen."))

    def pick_lut(self):
        dlg = Gtk.FileDialog(title="LUT laden (.cube)")
        f = Gtk.FileFilter(name="3D-LUT (.cube)")
        f.add_pattern("*.cube"); f.add_pattern("*.CUBE")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)

        def done(d, res):
            try:
                path = d.open_finish(res).get_path()
            except GLib.Error:
                return
            self.import_lut(path)
        dlg.open(self.tab.win, None, done)

    def import_lut(self, path):
        try:
            grade.parse_cube(path)
        except (OSError, ValueError) as e:
            return self.tab.notify(f"LUT geht nicht: {e}")
        os.makedirs(grade.LUT_DIR, exist_ok=True)
        dst = os.path.join(grade.LUT_DIR, os.path.basename(path))
        if os.path.abspath(path) != os.path.abspath(dst):
            shutil.copyfile(path, dst)
        self.set_lut(dst)
        self.tab.notify(f"LUT „{os.path.splitext(os.path.basename(dst))[0]}“ geladen.")

    def set_lut(self, path):
        self._look_set("lut", path)
        self.refresh_luts()

    def delete_lut(self, path):
        try:
            os.unlink(path)
        except OSError:
            pass
        if self.grade.get("lut") == path:
            self._look_set("lut", None)
        self.refresh_luts()

    # ----- Farbe angleichen (je Stück)
    def sync_cc_ui(self):
        if not hasattr(self, "cc_lbl"):
            return
        it = self.sel
        c = self.sources[it["src"]] if it else None
        self._cc_srcs = [i for i, x in enumerate(self.sources) if x["has_video"] and not x.get("img")
                         and (not it or i != it["src"])]
        self.cc_model.splice(0, self.cc_model.get_n_items(), [self.src_label(self.sources[i]) for i in self._cc_srcs])
        if not it or not self.has_v(it):
            self.cc_lbl.set_label("Erst das Stück anklicken, dessen Farben angepasst werden sollen – dann den Clip "
                                  "wählen, an dem es sich orientiert.")
        else:
            self.cc_lbl.set_label(f"{self.src_label(c)}" + (" · angeglichen" if it.get("cc") else "") + " → angleichen an:")

    def _frames(self, path, a, b, n=5):
        """n kleine Bilder (160×90, RGB) gleichmäßig aus [a, b] – als numpy-Feld."""
        import numpy as np
        out = []
        for k in range(n):
            t = a + (b - a) * (k + 0.5) / n
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf",
                                "scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
            if len(r.stdout) == 160 * 90 * 3:
                out.append(np.frombuffer(r.stdout, np.uint8).reshape(-1, 3) / 255.0)
        return np.concatenate(out) if out else None

    def match_color(self):
        import numpy as np
        it = self.sel
        if not it or not self.has_v(it):
            return self.tab.notify("Erst das Stück anklicken, das angeglichen werden soll.")
        k = self.cc_drop.get_selected()
        if k == Gtk.INVALID_LIST_POSITION or k >= len(self._cc_srcs):
            return self.tab.notify("Erst einen anderen Clip als Vorbild wählen.")
        rsi = self._cc_srcs[k]
        rc = self.sources[rsi]
        ref_it = next((i for i in self.items if i["src"] == rsi), None)
        ra, rb = (ref_it["s"], ref_it["e"]) if ref_it else (0.0, rc["dur"])
        tgt = self._frames(self.sources[it["src"]]["path"], it["s"], it["e"])
        ref = self._frames(rc["path"], ra, rb)
        if tgt is None or ref is None:
            return self.tab.notify("Bilder ließen sich nicht lesen.")
        # Mittelwert und Streuung je Kanal angleichen (Reinhard): out = g·in + o
        g = np.clip(ref.std(0) / np.maximum(tgt.std(0), 1e-3), 0.5, 2.0)
        o = ref.mean(0) - g * tgt.mean(0)
        self.save_undo("Farbe angleichen")
        it["cc"] = {"g": [round(float(x), 4) for x in g], "o": [round(float(x), 4) for x in o]}
        self.dirty = True
        self.refresh_stage()
        self.sync_cc_ui()
        self.tab.notify(f"An „{self.src_label(rc)}“ angeglichen.")

    def clear_match(self):
        it = self.sel
        if not it or "cc" not in it:
            return self.tab.notify("Das markierte Stück ist nicht angeglichen.")
        self.save_undo("Angleichen aufheben")
        it.pop("cc")
        self.dirty = True
        self.refresh_stage()
        self.sync_cc_ui()

    def save_look(self):
        dlg = Gtk.Window(title="Look speichern", transient_for=self.tab.win, modal=True, default_width=320)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=14, margin_bottom=14,
                      margin_start=14, margin_end=14)
        e = Gtk.Entry(placeholder_text="Name des Looks")
        box.append(e)

        def go(*_):
            name = e.get_text().strip()[:30]
            if not name or name in grade.PRESETS:
                return
            import settings_menu
            settings_menu.put("cutter_looks", self._own_looks() | {name: self.grade})
            self.refresh_looks()
            dlg.close()
            self.tab.notify(f"Look „{name}“ gespeichert.")
        e.connect("activate", go)
        box.append(self.button("Speichern", go, small=False))
        dlg.set_child(box)
        dlg.present()

    def delete_look(self, name):
        import settings_menu
        own = self._own_looks()
        own.pop(name, None)
        settings_menu.put("cutter_looks", own)
        self.refresh_looks()

    # ================= YouTube =================
    def yt_add(self, audio):
        url = self.yt_entry.get_text().strip()
        if self.yt_busy or not url:
            return
        if not url.startswith(("https://", "http://")):
            return self.tab.notify("Das ist kein Link.")
        exe = ytdlp()
        if not exe:
            return self.tab.notify("yt-dlp fehlt (sudo pacman -S yt-dlp).")
        os.makedirs(YT_DIR, exist_ok=True)
        cmd = [exe, "--no-playlist", "--progress", "--newline", "--print", "after_move:filepath",
               "-o", os.path.join(YT_DIR, "%(title).80B [%(id)s].%(ext)s")]
        cmd += (["-x", "--audio-format", "mp3", "--audio-quality", "0"] if audio else
                ["-f", "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b", "--merge-output-format", "mp4"])
        cmd += ["--", url]                            # Link nie als Option lesen
        env = os.environ | {"PATH": os.path.dirname(exe) + os.pathsep + os.environ.get("PATH", "")}   # deno daneben
        self.yt_busy = True
        self.yt_lbl.set_label("YouTube: verbinde …")
        self.yt_lbl.set_visible(True)

        def work():
            path, err = None, ""
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
                for line in p.stdout:
                    line = line.strip()
                    if line.startswith("[download]") and "%" in line:
                        GLib.idle_add(self.yt_lbl.set_label, "YouTube: " + line[10:].strip()[:40])
                    elif line.startswith("/") and os.path.exists(line):
                        path = line
                err = p.stderr.read()
                p.wait()
            except OSError as e:
                err = str(e)
            GLib.idle_add(done, path, err)

        def done(path, err):
            self.yt_busy = False
            self.yt_lbl.set_visible(False)
            if not path:
                msg = [l for l in err.splitlines() if "ERROR" in l] or err.splitlines() or ["?"]
                self.tab.notify("YouTube-Download fehlgeschlagen: " + msg[-1].replace("ERROR:", "").strip()[:90])
                return False
            self.yt_entry.set_text("")
            if self.sources:
                self.add_clips([path])
            else:
                self.load(path)
            return False
        threading.Thread(target=work, daemon=True).start()

    # ================= Laden / Quellen =================
    def probe(self, path):
        """ffprobe → Quelle (Dauer, Bildrate, Ton/Bild vorhanden, Größe)."""
        out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                             capture_output=True, text=True).stdout
        d = json.loads(out or "{}")
        streams = d.get("streams", [])
        v = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)   # Titelbild einer MP3 ist kein Video
        dur = float(d.get("format", {}).get("duration") or (v or {}).get("duration") or 0)
        num, _, den = (v or {}).get("avg_frame_rate", "30/1").partition("/")
        fps = float(num) / float(den) if float(den or 0) and float(num or 0) else 30.0
        w, h = int((v or {}).get("width") or 0), int((v or {}).get("height") or 0)
        rot = next((sd.get("rotation", 0) for sd in (v or {}).get("side_data_list", []) if "rotation" in sd), 0)
        if abs(int(rot)) % 180 == 90:                      # Handy hochkant: gespeichert quer + Drehung
            w, h = h, w
        return {"path": path, "dur": dur, "fps": fps, "has_video": v is not None,
                "has_audio": any(s.get("codec_type") == "audio" for s in streams),
                "w": w, "h": h, "hdr": (v or {}).get("color_transfer") in HDR_TRC,
                "bits": 10 if any(b in (v or {}).get("pix_fmt", "") for b in ("10", "12")) else 8,
                "thumbs": None, "wave": None, "poster": None, "media": None, "play": None}

    def probe_any(self, p):
        """Video, Musik oder Bild einlesen; None (mit Hinweis), wenn es nicht geht."""
        k = player.kind(p)
        if k == "image":
            return self.probe_image(p)
        if k not in ("video", "audio"):
            self.tab.notify(f"{os.path.basename(p)}: kein Video, keine Musik und kein Bild.")
            return None
        c = self.probe(p)
        if c["dur"] <= 0:
            self.tab.notify(f"{os.path.basename(p)} ließ sich nicht lesen.")
            return None
        return c

    def probe_image(self, p):
        """Bild → PNG im Zwischenspeicher (EXIF gedreht, höchstens 3840 px). PNG/WebP mit Transparenz = Sticker."""
        if not p.lower().endswith(IMG_EXT):
            self.tab.notify(f"{os.path.basename(p)}: dieses Bildformat geht nicht (PNG, JPG, WebP …).")
            return None
        try:
            from PIL import Image, ImageOps
            st = os.stat(p)
            out = os.path.join(IMG_DIR, hashlib.md5(f"{p}:{st.st_mtime_ns}".encode()).hexdigest() + ".png")
            im = Image.open(p)
            alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
            im = ImageOps.exif_transpose(im).convert("RGBA" if alpha else "RGB")
            if alpha and im.getchannel("A").getextrema()[0] == 255:
                alpha = False                                # Alphakanal, aber nichts durchsichtig
            im.thumbnail((3840, 3840))
            if not os.path.exists(out):
                os.makedirs(IMG_DIR, exist_ok=True)
                im.save(out + ".part.png")
                os.replace(out + ".part.png", out)
            tex = Gdk.Texture.new_from_filename(out)
        except Exception:
            self.tab.notify(f"{os.path.basename(p)} ließ sich nicht lesen.")
            return None
        return {"path": p, "file": out, "dur": IMG_DUR, "fps": 30.0, "has_video": True, "has_audio": False,
                "w": im.width, "h": im.height, "hdr": False, "bits": 8, "img": True, "alpha": alpha, "tex": tex,
                "thumbs": None, "wave": None, "poster": None, "media": None, "play": None}

    def load(self, path):
        """Neues Projekt mit einer Datei (Video oder Musik), ein gespeichertes Projekt (.scourge) – oder leer (path=None)."""
        if path and path.lower().endswith(cutedit.PROJECT_EXT):
            return self.load_project(path)
        self.stop()
        self.shutdown()
        self.load_token += 1
        self.tracks, self.flags = [1, 1], ["", ""]
        self.sources, self.items, self.sel, self.undo_stack, self.redo_stack = [], [], None, [], []
        self.markers, self.picked, self.mark_sel = [], set(), None
        self.project_file = None
        self.cover_t = None; self.sync_cover()
        self.subs = {"on": True, "style": self.subs.get("style", "classic"), "pos": None, "size": 1.0, "cues": [],
                     "words": [], "lang": self.subs.get("lang", "auto")}
        if hasattr(self, "sub_list"):
            self.refresh_subs()
        self.refresh_history(); self.refresh_markers()
        self.playhead, self.dirty = 0.0, False
        self.cur_src, self._driving = None, {}
        if path:
            self.add_clips([path], fresh=True)
        if not self.sources:
            self.afterload(True)

    def add_clips(self, paths, fresh=False):
        """Weitere Videos/Musik auf die Zeitleiste legen: Videos hinten auf Spur 1, Musik auf eine eigene Spur."""
        added = []
        for p in paths:
            c = self.probe_any(p)
            if c is not None:
                added.append(c)
        if not added:
            return
        self.mark_handy_seen([c["path"] for c in added])
        fresh = fresh or not self.items
        if not fresh:
            self.save_undo("Clips hinzufügen")
        new = []
        for c in added:
            self.sources.append(c)
            si = len(self.sources) - 1
            self.setup_play(c, self.load_token)          # Musik → Opus (GStreamer-MP3-Absturz), 4K/HDR → Proxy
            new.append(self.place_source(si))
        if fresh:
            self.recalc()                     # ein frisch geöffnetes Video ist noch keine Änderung
        else:
            self.mark_dirty()
        self.afterload(fresh)
        if not fresh:
            self.show_item(next((i for i in new if self.has_v(i)), new[0]))
        token = self.load_token
        for c in added:
            threading.Thread(target=self.make_strips, args=(c, token), daemon=True).start()

    def place_source(self, si):
        """Ganzen Clip ablegen: Videos hinten auf Spur 1, Musik auf eine freie Spur ab 0:00."""
        c = self.sources[si]
        if c.get("img") and c.get("alpha") and self.items:
            pos = self.playhead if self.playhead < self.dur - 0.1 else 0.0
            if self.lane_locked(0) or any(i["lane"] == 0 and i["pos"] < pos + IMG_LEN and i["pos"] + self.length(i) > pos for i in self.items):
                self.insert_lane(0, True)                    # alles eine Spur tiefer, Sticker ganz oben
            it = self.new_item(si, 0.0, IMG_LEN, pos, 0)
            it["tf"] = {"scale": 0.35, "fit": "fit"}
            it["pos"] = self.free_pos(it)
            return it
        if c["has_video"]:
            lane = self.main_lane()
            pos = self.lane_end(lane)
        else:
            lane, pos = self.free_lane_for_audio(), 0.0
        return self.new_item(si, 0.0, IMG_LEN if c.get("img") else c["dur"], pos, lane)

    def has_v(self, it):
        return self.sources[it["src"]]["has_video"] and it.get("part") != "a"

    def has_a(self, it):
        return self.sources[it["src"]]["has_audio"] and it.get("part") != "v"

    def alinks(self):
        """Reine Ton-Überblendungen (axf) zwischen direkt aneinanderliegenden Stücken: {id: {"in": Dauer, "out": Dauer}}."""
        out = {}
        for b in self.items:
            if b.get("axf") and self.has_a(b):
                a = next((o for o in self.items if o is not b and o["lane"] == b["lane"] and self.has_a(o)
                          and abs(o["pos"] + self.length(o) - b["pos"]) < 1e-3), None)
                if a:
                    d = min(b["axf"]["d"], self.length(a), self.length(b))
                    out.setdefault(b["id"], {})["in"] = d
                    out.setdefault(a["id"], {})["out"] = d
        return out

    def full_frame(self, it):
        """Deckt das Stück das ganze Bild (oder ist es Ton)? Nur solche bekommen Übergänge mit Nachbarn."""
        c = self.sources[it["src"]]
        return (not self.has_v(it)) or (tf_identity(it) and not c.get("alpha"))

    def links(self):
        """Übergänge zwischen direkt aneinanderliegenden Stücken derselben Spur (beide Vollbild oder beide Ton):
        {id: {"in": (vorher, Dauer, Art), "out": (nachher, Dauer, Art)}}."""
        out, lanes = {}, {}
        for i in self.items:
            lanes.setdefault(i["lane"], []).append(i)
        for its in lanes.values():
            its.sort(key=lambda i: i["pos"])
            for a, b in zip(its, its[1:]):
                typ = (b.get("tin") or {}).get("type")
                if (typ in TRANS and abs(a["pos"] + self.length(a) - b["pos"]) < 1e-3 and self.full_frame(a)
                        and self.full_frame(b) and self.has_v(a) == self.has_v(b)):
                    d = min(b["tin"]["d"], self.length(a), self.length(b))
                    out.setdefault(b["id"], {})["in"] = (a, d, typ)
                    out.setdefault(a["id"], {})["out"] = (b, d, typ)
        return out

    def add_text(self, style="Titel"):
        """Neues Textstück am Abspielkopf, ganz oben, 4 s."""
        it = self.add_layer({"text": "Titel"} | TEXT_STYLES[style] | {"style": style}, "Text")
        if it is None:
            return
        it["tin"] = {"type": "rise", "d": FADES["rise"][1]}
        it["tout"] = {"type": "fade", "d": FADES["fade"][1]}
        self.refresh_stage()
        self.sync_text_ui()
        GLib.idle_add(lambda: (self.txt_view.grab_focus(), False)[-1])

    def add_layer(self, spec, label):
        """Text oder Form als neues Stück am Abspielkopf, oberste Spur, 4 s."""
        if not self.sources:
            return self.tab.notify("Erst ein Video laden – dann Texte und Formen darüberlegen.")
        self.save_undo(label)
        si = self.text_source(spec)
        pos = self.playhead if self.playhead < self.dur - 0.1 else 0.0
        if self.lane_locked(0) or any(i["lane"] == 0 and i["pos"] < pos + 4 and i["pos"] + self.length(i) > pos for i in self.items):
            self.insert_lane(0, True)
        it = self.new_item(si, 0.0, 4.0, pos, 0)
        it["pos"] = self.free_pos(it)
        it["txt"] = spec
        self.sel = it
        self.mark_dirty()
        self.after_edit()
        self.show_item(it)
        self.insp_btns["clip"].set_active(True)
        return it

    def text_source(self, spec):
        """Quelle für einen Text anlegen (gerendert in Projektgröße); liefert ihren Index."""
        W, H = self.out_size()
        path, span = render_text(spec, W, H)
        c = {"path": path, "file": path, "dur": IMG_DUR, "fps": 30.0, "has_video": True, "has_audio": False,
             "w": W, "h": H, "hdr": False, "bits": 8, "img": True, "alpha": True, "text": True, "span": span,
             "tex": Gdk.Texture.new_from_filename(path), "thumbs": None, "wave": None, "poster": None, "media": None,
             "play": None, "txt_key": (path, W, H)}
        self.sources.append(c)
        threading.Thread(target=self.make_strips, args=(c, self.load_token), daemon=True).start()
        return len(self.sources) - 1

    def sync_text_sources(self):
        """Jedes Textstück hat ein eigenes, aktuelles Bild (nach Bearbeiten, Rückgängig, Formatwechsel)."""
        W, H = self.out_size()
        seen = set()
        changed = False
        for it in self.items:
            if not it.get("txt"):
                continue
            c = self.sources[it["src"]]
            path, span = render_text(it["txt"], W, H)
            if it["src"] in seen or not c.get("text"):      # geteilt (kopiert) → eigene Quelle
                it["src"] = self.text_source(it["txt"])
                changed = True
            elif c.get("txt_key") != (path, W, H):
                c.update(path=path, file=path, span=span, w=W, h=H, txt_key=(path, W, H),
                         tex=Gdk.Texture.new_from_filename(path))
                threading.Thread(target=self.make_strips, args=(c, self.load_token), daemon=True).start()
                changed = True
            seen.add(it["src"])
        if changed:
            self.refresh_stage()
        return changed

    def set_txt(self, key, val, label="Text"):
        it = self.sel
        if self._txtlock or not it or not it.get("txt") or it["txt"].get(key) == val:
            return
        if self._tf_undo != (it["id"], "txt_" + key):
            self.save_undo(label)
            self._tf_undo = (it["id"], "txt_" + key)
        if self._tf_timer:
            GLib.source_remove(self._tf_timer)
        self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        it["txt"] = {**it["txt"], key: val}
        self.dirty = True
        self.sync_text_sources()
        self.timeline.queue_draw()

    def set_text_style(self, name):
        it = self.sel
        if self._txtlock or not it or not it.get("txt"):
            return
        self.save_undo("Textstil")
        self._tf_undo = None
        it["txt"] = {"text": it["txt"].get("text", "")} | TEXT_STYLES[name] | {"style": name}
        self.dirty = True
        self.sync_text_sources()
        self.sync_text_ui()

    def set_text_anim(self, key, typ):
        it = self.sel
        if self._txtlock or not it:
            return
        cur = (it.get(key) or {}).get("type", "none")
        if cur == typ:
            return
        self.save_undo("Text-Animation")
        if typ == "none":
            it.pop(key, None)
        else:
            it[key] = {"type": typ, "d": FADES[typ][1]}
        self.dirty = True
        self.refresh_stage()
        self.sync_trans_ui()

    def build_text_card(self, p):
        self._txtlock = False
        c = self.card(p, "Text")
        self.text_card = c
        self.txt_view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=8,
                                     right_margin=8, height_request=60)
        self.txt_view.add_css_class("pb")
        self._txt_timer = None

        def changed(buf):
            if self._txtlock:
                return
            if self._txt_timer:
                GLib.source_remove(self._txt_timer)
            self._txt_timer = GLib.timeout_add(300, lambda: (setattr(self, "_txt_timer", None),
                                                             self.set_txt("text", buf.get_text(*buf.get_bounds(), False)), False)[-1])
        self.txt_view.get_buffer().connect("changed", changed)
        c.append(self.txt_view)
        self.style_btns = {}
        tiles, group = [], None
        icons = {"Titel": "󰗴", "Kino": "󰿎", "Plakativ": "󰊄", "Untertitel": "󰨖", "Minimal": "󰛖", "Zitat": "󰉾",
                 "Neon": "󰛨", "Etikett": "󰓹"}
        for name in TEXT_STYLES:
            b = self.tile(icons[name], name, lambda btn, n=name: btn.get_active() and self.set_text_style(n),
                          f"Stil „{name}“ (der Text bleibt)", toggle=True, group=group)
            group = group or b
            self.style_btns[name] = b
            tiles.append(b)
        self._style_none = Gtk.ToggleButton(group=group, visible=False)
        c.append(self.grid(tiles, cols=4))
        c.append(self._style_none)
        row = Gtk.Box(spacing=6)
        self.font_drop = Gtk.DropDown(model=Gtk.StringList.new(list(TEXT_FONTS)), hexpand=True)
        self.font_drop.add_css_class("pb")
        self.font_drop.connect("notify::selected", lambda d, *_: self.set_txt("font", TEXT_FONTS[d.get_selected()], "Schrift"))
        row.append(self.font_drop)
        self.color_btn = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        self.color_btn.set_tooltip_text("Textfarbe")
        self.color_btn.connect("notify::rgba", lambda b, *_: self.set_txt("color", "#%02x%02x%02x" % tuple(
            int(round(v * 255)) for v in (b.get_rgba().red, b.get_rgba().green, b.get_rgba().blue)), "Textfarbe"))
        row.append(self.color_btn)
        c.append(row)
        srow = Gtk.Box(spacing=8)
        sl = Gtk.Label(label="Größe", xalign=0, width_chars=11)
        sl.add_css_class("note")
        self.size_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 2, 20, 0.5)
        self.size_scale.set_hexpand(True); self.size_scale.add_css_class("pb")
        self.size_scale.connect("value-changed", lambda sc: self.set_txt("size", round(sc.get_value() / 100, 4), "Textgröße"))
        srow.append(sl); srow.append(self.size_scale)
        c.append(srow)
        self.upper_btn = self.tile("󰬶", "GROSS", lambda b: self.set_txt("upper", b.get_active()), "Alles in Großbuchstaben",
                                   toggle=True)
        self.shadow_btn = self.tile("󰘴", "Schatten", lambda b: self.set_txt("shadow", 0.6 if b.get_active() else 0.0),
                                    "Weicher Schatten – besser lesbar auf hellem Bild", toggle=True)
        self.box_btn = self.tile("󰆟", "Kasten", lambda b: self.set_txt("box", b.get_active()), "Halbdurchsichtiger Kasten hinter dem Text",
                                 toggle=True)
        c.append(self.grid([self.upper_btn, self.shadow_btn, self.box_btn], cols=3))
        self.anim_btns = {}
        for key, title in (("tin", "Erscheinen"), ("tout", "Verschwinden")):
            l = Gtk.Label(label=title, xalign=0)
            l.add_css_class("keys-title")
            c.append(l)
            tiles, group = [], None
            self.anim_btns[key] = {}
            for typ, icon, name in (("none", "󰜺", "Sofort"), ("fade", "◐", "Blenden"), ("rise", "󰁝", "Von unten"),
                                    ("slide", "󰁔", "Seitlich"), ("reveal", "󰗴", "Aufdecken"), ("blur", "◌", "Unschärfe")):
                b = self.tile(icon, name, lambda btn, key=key, typ=typ: btn.get_active() and self.set_text_anim(key, typ),
                              {"none": "Ohne Animation", "fade": "Weich ein-/ausblenden", "rise": "Gleitet von unten herein / nach unten weg",
                               "slide": "Gleitet von links herein / nach links weg", "reveal": "Wird von links nach rechts aufgedeckt",
                               "blur": "Aus der Unschärfe scharf / verschwimmt"}[typ], toggle=True, group=group)
                group = group or b
                self.anim_btns[key][typ] = b
                tiles.append(b)
            c.append(self.grid(tiles, cols=3))
        c.append(self.note("Lage und Größe: in der Vorschau ziehen (Strg+Mausrad) oder unter „Anpassen“ – auch mit Keyframes."))
        c.set_visible(False)

    def sync_text_ui(self):
        if not hasattr(self, "text_card"):
            return
        it = self.sel
        t = it.get("txt") if it else None
        self.sync_shape_ui(t)
        self.text_card.set_visible(bool(t) and not t.get("shape"))
        if not t or t.get("shape"):
            return
        sp = text_spec(t)
        self._txtlock = True
        buf = self.txt_view.get_buffer()
        if buf.get_text(*buf.get_bounds(), False) != sp["text"]:
            buf.set_text(sp["text"])
        (self.style_btns.get(sp.get("style")) or self._style_none).set_active(True)
        if sp["font"] in TEXT_FONTS:
            self.font_drop.set_selected(TEXT_FONTS.index(sp["font"]))
        rgba = Gdk.RGBA()
        rgba.parse(sp["color"])
        self.color_btn.set_rgba(rgba)
        self.size_scale.set_value(sp["size"] * 100)
        self.upper_btn.set_active(bool(sp["upper"]))
        self.shadow_btn.set_active(sp["shadow"] > 0.01)
        self.box_btn.set_active(bool(sp["box"]))
        for key in ("tin", "tout"):
            typ = (it.get(key) or {}).get("type", "none")
            if typ in self.anim_btns[key]:
                self.anim_btns[key][typ].set_active(True)
        self._txtlock = False

    def main_lane(self):
        """Spur der Hauptfolge: die mit dem meisten Video (Sticker/Bild-im-Bild liegen darüber)."""
        tot = {}
        for i in self.items:
            c = self.sources[i["src"]]
            if self.has_v(i) and not c.get("img") and tf_identity(i):
                tot[i["lane"]] = tot.get(i["lane"], 0) + self.length(i)
        lane = max(tot, key=tot.get) if tot else 0
        if self.lane_locked(lane):                       # gesperrt: auf die unterste freie Bildspur, sonst eine neue
            lane = next((l for l in reversed(range(self.tracks[0])) if not self.lane_locked(l)), None)
            if lane is None:
                self.insert_lane(0, True)
                lane = 0
        return lane

    def new_item(self, src, s, e, pos, lane):
        it = {"id": self._next_id, "src": src, "s": s, "e": e, "pos": pos, "lane": lane}
        self._next_id += 1
        self.items.append(it)
        return it

    def lane_end(self, lane):
        return max((i["pos"] + i["e"] - i["s"] for i in self.items if i["lane"] == lane), default=0.0)

    def alane(self, it):
        """Tonspur, auf der der mit dem Bild verknüpfte Ton liegt (None: nur Bild oder nur Ton)."""
        return it.get("alane") if self.has_v(it) and self.has_a(it) else None

    def used_lanes(self):
        return {i["lane"] for i in self.items} | {self.alane(i) for i in self.items}

    def place_linked(self):
        """Verknüpfter Ton bekommt einen freien Platz auf einer Tonspur; das gerade bewegte Stück weicht aus."""
        busy = {}
        for i in self.items:
            if not self.has_v(i):
                busy.setdefault(i["lane"], []).append((i["pos"], i["pos"] + self.length(i)))
        linked = [i for i in self.items if self.has_v(i) and self.has_a(i)]
        linked.sort(key=lambda i: i is self.sel or i["id"] in self.picked)
        for it in linked:
            a, b = it["pos"], it["pos"] + self.length(it)
            lo, hi = self.zone(False)
            want = it.get("alane", lo)
            lane = next((l for l in [want] + [l for l in range(lo, hi) if not self.lane_locked(l)] if lo <= l < hi and not any(
                a < y - 1e-6 and b > x + 1e-6 for x, y in busy.get(l, ()))), None)
            if lane is None:
                lane = hi if self.insert_lane(hi, False) else lo
            it["alane"] = lane
            busy.setdefault(lane, []).append((a, b))

    def free_lane_for_audio(self):
        self.fix_lanes()
        nv, na = self.tracks
        used = self.used_lanes()
        lane = next((l for l in range(nv, nv + na) if l not in used and not self.lane_locked(l)), None)
        if lane is None:
            lane = nv + na if self.insert_lane(nv + na, False) else nv
        return lane

    def zone(self, video):
        """Spuren [lo, hi) für Bild bzw. Ton."""
        nv, na = self.tracks
        return (0, nv) if video else (nv, nv + na)

    def insert_lane(self, at, video):
        """Leere Spur an Stelle at; alles ab dort rückt eine tiefer."""
        if self.lane_count() >= MAX_LANES:
            return False
        for i in self.items:
            for k in ("lane", "alane"):
                if i.get(k, -1) >= at:
                    i[k] += 1
        self.flags.insert(at, "")
        self.tracks[0 if video else 1] += 1
        return True

    def drop_lane(self, at):
        """Leere Spur at wegnehmen (die letzte Bild- und Tonspur bleibt)."""
        kind = 0 if at < self.tracks[0] else 1
        if self.tracks[kind] < 2 or at in self.used_lanes():
            return
        for i in self.items:
            for k in ("lane", "alane"):
                if i.get(k, -1) > at:
                    i[k] -= 1
        del self.flags[at]
        self.tracks[kind] -= 1

    def shift_lanes(self, it, group, d, extra=None):
        """it (samt gleichartigen Stücken der Gruppe) um d Spuren verschieben; über den Rand hinaus entsteht eine neue
        Spur (Ton nur unten: die Reihenfolge ist dort egal), mit extra (dict) höchstens je eine oben/unten. Liefert, ob eine entstanden ist."""
        v = self.has_v(it)
        g = [o for o in group if self.has_v(o) == v]
        lo, hi = self.zone(v)
        top, low = min(o["lane"] for o in g), max(o["lane"] for o in g)
        made = False
        for side, over, at in (("top", v and top + d < lo, lo), ("bot", low + d >= hi, hi)):
            if over and not (extra or {}).get(side) and self.insert_lane(at, v):
                made = True
                if extra is not None:
                    extra[side] = True
        lo, hi = self.zone(v)
        d = max(lo - min(o["lane"] for o in g), min(hi - 1 - max(o["lane"] for o in g), d))
        for o in g:
            o["lane"] += d
        return made

    def fix_lanes(self, compact=False):
        """Bild oben, Ton unten – Altes (gemischte Spuren) wird getrennt, die Reihenfolge bleibt. compact: leere Spuren weg."""
        nv = self.tracks[0]
        if compact or any((i["lane"] < nv) != self.has_v(i) for i in self.items):
            rows = [sorted({i["lane"] for i in self.items if self.has_v(i) == v}) for v in (True, False)]
            rows[1] = sorted(set(rows[1]) | {l for l in map(self.alane, self.items) if l is not None and l >= nv})
            self.tracks = [max(1, len(r)) for r in rows]
            old = self.flags + [""] * MAX_LANES
            self.flags = [old[l] for l in rows[0]] or [""]
            self.flags += [old[l] for l in rows[1]] or [""]
            for i in self.items:
                al = i.pop("alane", None)
                if al in rows[1]:
                    i["alane"] = self.tracks[0] + rows[1].index(al)
                i["lane"] = rows[0].index(i["lane"]) if self.has_v(i) else self.tracks[0] + rows[1].index(i["lane"])
        top = max([i["lane"] for i in self.items] + [l for l in map(self.alane, self.items) if l is not None], default=0)
        self.tracks[1] = max(self.tracks[1], top + 1 - self.tracks[0])
        self.flags = (self.flags + [""] * self.lane_count())[:self.lane_count()]
        self.place_linked()

    def lane_off(self, lane):
        """Spur ausgeblendet bzw. stumm: selbst aus oder eine andere derselben Art ist solo."""
        lo, hi = self.zone(lane < self.tracks[0])
        f = lambda l: self.flags[l] if l < len(self.flags) else ""
        return "m" in f(lane) or (any("s" in f(l) for l in range(lo, hi)) and "s" not in f(lane))

    def shown(self, it):
        return self.has_v(it) and not self.lane_off(it["lane"])

    def heard(self, it):
        al = self.alane(it)
        return self.has_a(it) and not it.get("mute") and not self.lane_off(it["lane"] if al is None else al)

    def lane_locked(self, lane):
        return lane is not None and lane < len(self.flags) and "l" in self.flags[lane]

    def locked(self, it):
        return self.lane_locked(it["lane"]) or self.lane_locked(self.alane(it))

    def toggle_flag(self, lane, key):
        f = self.flags[lane]
        self.flags[lane] = f.replace(key, "") if key in f else f + key
        self.picked = {i["id"] for i in self.items if i["id"] in self.picked and not self.locked(i)}
        if self.sel and self.locked(self.sel):
            self.sel = None
        self.mark_dirty(undoable=False)
        self.cur_src = None                              # Bild neu zusammensetzen
        self._stage_key = None
        self.sync_players(self.playhead)
        self.picture.queue_draw()
        self.refresh_list()

    def lane_name(self, lane):
        nv = self.tracks[0]
        return f"V{nv - lane}" if lane < nv else f"A{lane - nv + 1}"

    def compact_lanes(self):
        self.save_undo("Leere Spuren entfernen")
        self.fix_lanes(compact=True)
        self.mark_dirty()
        self.after_edit()

    def _playable(self, c, out):
        c["play"] = out
        if c in self.sources:
            self.sync_players(self.playhead, force=True)
        return False

    def afterload(self, fresh):
        v = self.first_video()
        self.fps = v["fps"] if v else 30.0
        self.has_audio = any(c["has_audio"] for c in self.sources)
        self.has_video = any(c["has_video"] for c in self.sources)
        self.path = self.sources[0]["path"] if self.sources else None
        extra = len(self.sources) - 1
        self.recalc()
        if self.sources:
            self.title = f"Schnitt: {os.path.basename(self.path)}" + (f" + {extra}" if extra else "")
            self.subtitle = (f"{fmt(self.dur, False)} · " + (f"{v['w']}×{v['h']} · {self.fps:.0f} fps" if v else "nur Ton")
                             + (" · HDR" if v and v.get("hdr") else "") + (f" · {len(self.sources)} Clips" if extra else ""))
        else:
            self.title, self.subtitle = "Neues Projekt", "Medien hinzufügen oder hierher ziehen"
        if self.project_file:
            self.title = "Projekt: " + os.path.splitext(os.path.basename(self.project_file))[0]
        self.sync_export()
        self.apply_project()
        if self.empty.get_visible() != (not self.items):
            self.insp_btns["edit" if self.items else "media"].set_active(True)
        self.empty.set_visible(not self.items)
        if not self.items:
            self.refresh_recent()
            self.picture.set_paintable(None)
            self.audio_hint.set_visible(False)
        if fresh:
            self.zoom_fit()
            self.seek(0)
            self.find_drafts()
        self.refresh_list()
        self.refresh_clips()
        self.resize_timeline()
        self.proxy_progress()
        self.tab.set_title(self.title, self.subtitle)
        GLib.timeout_add(300, lambda: (self.timeline.grab_focus(), False)[-1])

    def sync_export(self):
        """Nur Musik im Projekt: es gibt nur Ton-Export (MP3)."""
        if self.sources and not self.has_video:
            self.fmt_btns[3].set_active(True)
        for i in (0, 1, 2):
            self.fmt_btns[i].set_sensitive(self.has_video or not self.sources)

    def make_strips(self, c, token):
        """Vorschaubilder und Tonwelle für die Zeitleiste (im Hintergrund), je Quelle."""
        with _STRIP_SEM:
            if token == self.load_token:      # beim Warten schon ein anderes Projekt geladen → sparen
                self._make_strips(c, token)

    def _make_strips(self, c, token):
        if c.get("img"):
            return self._image_strips(c, token)
        path, dur = c["path"], c["dur"]
        n = max(4, min(80, int(dur / 2) + 4))
        thumbs = b""
        if c["has_video"]:
            thumbs = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                                     f"fps={n / max(dur, 0.1):.5f},scale=-2:96,tile={n}x1", "-frames:v", "1",
                                     "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        poster = b""
        if c["has_video"]:
            poster = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{min(1.0, dur * 0.1):.2f}", "-i", path, "-frames:v", "1",
                                     "-vf", "scale=192:108:force_original_aspect_ratio=increase,crop=192:108",
                                     "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        wave = None
        if c["has_audio"]:
            try:
                wave = cutedit.audio_peaks(path)
            except OSError:
                pass
        self._apply_strips(c, token, thumbs, wave, poster)
        if c["has_audio"]:
            try:
                ton = analyse_audio(path)
            except Exception:
                ton = None
            if ton and ton.get("beats"):                  # früher erkannte Beats gleich mitnehmen
                c["beats"] = ton["beats"]
            GLib.idle_add(lambda: (c.update(ton=ton), self.sync_ton_ui(), self.timeline.queue_draw(), False)[-1] if ton else False)

    def _image_strips(self, c, token):
        from PIL import Image, ImageOps
        im = Image.open(c["file"]).convert("RGBA")
        th = im.copy()
        th.thumbnail((400, 96))
        bg = Image.new("RGBA", th.size, (40, 40, 40, 255))      # Durchsichtiges auf Grau, sonst sieht man nichts
        bg.alpha_composite(th)
        po = ImageOps.fit(im, (192, 108))
        pbg = Image.new("RGBA", po.size, (40, 40, 40, 255))
        pbg.alpha_composite(po)
        out = []
        for img in (bg, pbg):
            buf = io.BytesIO()
            img.save(buf, "PNG")
            out.append(buf.getvalue())
        self._apply_strips(c, token, out[0], None, out[1])

    def _apply_strips(self, c, token, thumbs, wave, poster):
        def apply():
            if token != self.load_token:  # inzwischen ein anderes Projekt geladen
                return False
            try:
                c["thumbs"] = surface_from_png(thumbs)
                c["wave"] = wave
                c["poster"] = Gdk.Texture.new_from_bytes(GLib.Bytes.new(poster)) if poster else None
            except Exception:
                pass
            self.timeline.queue_draw()
            self.refresh_clips()
            return False
        GLib.idle_add(apply)

    # ================= Clips-Liste =================
    def refresh_clips(self):
        while (c := self.clip_list.get_first_child()):
            self.clip_list.remove(c)
        tiles = [self.media_tile(i, c) for i, c in enumerate(self.sources)
                 if not (c.get("derived") or c.get("freeze") or c.get("text"))]
        tiles.append(self.tile(I["add"], "Hinzufügen", self.pick_add,
                               "Videos, Musik oder Bilder auf die Zeitleiste legen (auch per Ziehen ins Fenster). "
                               "PNG mit Transparenz landet als Sticker oben drüber"))
        g = self.grid(tiles)
        g.set_hexpand(True)
        self.clip_list.append(g)

    def remove_source(self, si):
        if len(self.sources) < 2:
            return self.tab.notify("Ein Clip muss bleiben.")
        self.stop()
        self.save_undo()
        gone = self.sources[si]
        for k in MKEY:
            retire_media(gone.get(k), self.picture)
        self.items = [i for i in self.items if i["src"] != si]
        for i in self.items:
            if i["src"] > si:
                i["src"] -= 1
        del self.sources[si]
        self.undo_stack, self.redo_stack = [], []      # Quellen-Nummern haben sich verschoben
        self.refresh_history()
        self.sel = None
        self.cur_src, self._driving = None, {}
        self.mark_dirty()
        self.afterload(False)
        self.seek(min(self.playhead, self.dur))

    def pick_add(self):
        self.pause()
        dlg = Gtk.FileDialog(title="Videos oder Musik hinzufügen")
        f = Gtk.FileFilter(name="Videos, Musik und Bilder")
        f.add_mime_type("video/*")
        f.add_mime_type("audio/*")
        f.add_mime_type("image/*")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        if self.path:
            dlg.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.path)))

        def done(d, res):
            try:
                files = d.open_multiple_finish(res)
            except GLib.Error:
                return
            paths = [files.get_item(i).get_path() for i in range(files.get_n_items())]
            self.add_clips([p for p in paths if p])
        dlg.open_multiple(self.tab.win, None, done)

    def on_drop(self, _t, files, *_):
        paths = [f.get_path() for f in files.get_files() if f.get_path()]
        if not paths:
            return False
        if paths[0].lower().endswith(cutedit.PROJECT_EXT):
            self.tab.open_cutter(paths[0])
        elif self.sources:
            self.add_clips(paths)
        else:
            self.load(paths[0])
            if len(paths) > 1:
                self.add_clips(paths[1:])
        return True

    def pick_other(self):
        self.pause()
        dlg = Gtk.FileDialog(title="Anderes Video schneiden")
        f = Gtk.FileFilter(name="Videos und Musik")
        f.add_mime_type("video/*")
        f.add_mime_type("audio/*")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        if self.path:
            dlg.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.path)))

        def done(d, res):
            try:
                path = d.open_finish(res).get_path()
            except GLib.Error:
                return
            if path:
                self.tab.open_cutter(path)
        dlg.open(self.tab.win, None, done)

    def open_folder(self):
        if self.path:
            Gtk.FileLauncher(file=Gio.File.new_for_path(self.path)).open_containing_folder(self.tab.win, None, None)

    # ================= Vom Handy =================
    def _handy_seen(self):
        try:
            import settings_menu
            return set(settings_menu.get("handy_seen", []) or [])
        except Exception:
            return set()

    def mark_handy_seen(self, paths, all_=False):
        names = {os.path.basename(p) for p in paths if os.path.dirname(os.path.abspath(p)) == HANDY_DIR}
        if not names:
            return
        try:
            import settings_menu
            seen = self._handy_seen() | names
            settings_menu.put("handy_seen", sorted(seen)[-2000:])
        except Exception:
            pass
        GLib.idle_add(lambda: self.refresh_handy() and False)

    def handy_files(self):
        try:
            with os.scandir(HANDY_DIR) as it:
                fs = [(e.stat().st_mtime, e.path) for e in it
                      if e.is_file() and player.kind(e.path) == "video" and not e.name.startswith(".")]
        except OSError:
            return []
        return [p for _, p in sorted(fs, reverse=True)]

    def refresh_handy(self):
        """Karte „Vom Handy“: neueste Videos aus ~/Videos/Handy, nicht übernommene der letzten Tage mit NEU."""
        if self._handy_mon is None and os.path.isdir(HANDY_DIR):
            self._handy_mon = Gio.File.new_for_path(HANDY_DIR).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            self._handy_mon.set_rate_limit(2000)
            self._handy_mon.connect("changed", lambda *a: a[3] in (Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                                                                  Gio.FileMonitorEvent.DELETED,
                                                                  Gio.FileMonitorEvent.MOVED_IN,
                                                                  Gio.FileMonitorEvent.MOVED_OUT) and self.refresh_handy())
        files = self.handy_files()
        self.handy_card.set_visible(bool(files))
        while (w := self.handy_box.get_first_child()):
            self.handy_box.remove(w)
        if not files:
            return True
        seen, limit = self._handy_seen(), time.time() - HANDY_NEW_DAYS * 86400
        new = [p for p in files if os.path.basename(p) not in seen and os.path.getmtime(p) > limit]
        shown = (new + [p for p in files if p not in new])[:6]
        self.handy_card.set_title(f"Vom Handy · {len(new)} neu" if new else "Vom Handy")
        tiles = [self.handy_tile(p, p in new) for p in shown]
        self.handy_box.append(self.grid(tiles))
        row = Gtk.Box(spacing=6, homogeneous=True)
        row.append(self.button("󰉋  Alle zeigen", self.pick_handy, "Ordner ~/Videos/Handy im Dateidialog öffnen"))
        if new:
            row.append(self.button("󰄬  Alle gesehen", lambda: self.mark_handy_seen(new), "NEU-Markierungen entfernen"))
        self.handy_box.append(row)
        return True

    def handy_tile(self, path, new):
        b = Gtk.Button(tooltip_text=os.path.basename(path) + "\nKlick: in die Zeitleiste legen")
        b.add_css_class("cut-tile")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        ov = Gtk.Overlay()
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, height_request=62, overflow=Gtk.Overflow.HIDDEN)
        pic.add_css_class("cut-canvas")
        ov.set_child(pic)
        if new:
            m = Gtk.Label(label="NEU", halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=3, margin_top=3)
            m.add_css_class("cut-new")
            ov.add_overlay(m)
        box.append(ov)
        t = time.localtime(os.path.getmtime(path))
        name = Gtk.Label(label=time.strftime("%d.%m. %H:%M", t), ellipsize=3, max_width_chars=10)
        name.add_css_class("tile-name")
        box.append(name)
        b.set_child(box)
        self.handy_poster(path, pic)

        def go():
            if self.sources:
                self.add_clips([path])
            else:
                self.load(path)
        b.connect("clicked", lambda *_: go())
        return b

    def handy_poster(self, path, pic):
        """Vorschaubild aus dem Zwischenspeicher, sonst im Hintergrund per ffmpeg (höchstens 2 gleichzeitig)."""
        st = os.stat(path)
        out = os.path.join(HANDY_CACHE, hashlib.md5(f"{path}:{st.st_mtime_ns}".encode()).hexdigest() + ".jpg")

        def show():
            try:
                pic.set_paintable(Gdk.Texture.new_from_filename(out))
            except GLib.Error:
                pass
            return False
        if os.path.exists(out):
            return show()

        def work():
            with _STRIP_SEM:
                os.makedirs(HANDY_CACHE, exist_ok=True)
                tmp = out + ".part.jpg"
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", path, "-frames:v", "1", "-vf",
                                    "scale=192:108:force_original_aspect_ratio=increase,crop=192:108", tmp],
                                   capture_output=True)
                if r.returncode == 0 and os.path.exists(tmp):
                    os.replace(tmp, out)
                    GLib.idle_add(show)
        threading.Thread(target=work, daemon=True).start()

    def pick_handy(self):
        self.pause()
        dlg = Gtk.FileDialog(title="Videos vom Handy", initial_folder=Gio.File.new_for_path(HANDY_DIR))

        def done(d, res):
            try:
                files = d.open_multiple_finish(res)
            except GLib.Error:
                return
            paths = [files.get_item(i).get_path() for i in range(files.get_n_items())]
            paths = [p for p in paths if p]
            if paths and not self.sources:
                self.load(paths[0])
                paths = paths[1:]
            if paths:
                self.add_clips(paths)
        dlg.open_multiple(self.tab.win, None, done)

    # ================= Zwischenstände =================
    def _draft_key(self):
        paths = sorted(c["path"] for c in self.sources)
        return hashlib.sha1("\n".join(paths).encode()).hexdigest()[:12]

    def project_dict(self):
        return {"sources": [c["path"] for c in self.sources],
                "derived": {str(i): {"derived": c.get("derived"), "freeze": c.get("freeze"), "text": c.get("text"),
                                     "span": c.get("span"), "alpha": c.get("alpha") if c.get("vp9a") else None,
                                     "vp9a": c.get("vp9a")} for i, c in enumerate(self.sources)
                            if c.get("derived") or c.get("freeze") or c.get("text")},
                "items": [{k: i[k] for k in ("src", "s", "e", "pos", "lane") + ITEM_KEYS if k in i} for i in self.items],
                "tracks": self.tracks, "flags": self.flags, "markers": self.markers, "cover": self.cover_t, "subs": self.subs,
                "playhead": self.playhead, "grade": self.grade, "proj": self.proj, "saved": time.time()}

    def save_draft(self, quiet=False):
        if not self.sources:
            return
        os.makedirs(DRAFTS, exist_ok=True)
        data = self.project_dict()
        tmp = os.path.join(DRAFTS, f".{self._draft_key()}.tmp")
        with open(tmp, "w") as f:
            json.dump(data, f)
        os.replace(tmp, os.path.join(DRAFTS, self._draft_key() + ".json"))
        # zusätzlich unter dem Pfad der ersten Datei auffindbar machen (Dateien neu öffnen → Hinweis)
        idx = os.path.join(DRAFTS, "index.json")
        try:
            index = json.load(open(idx))
        except (OSError, ValueError):
            index = {}
        for c in self.sources:
            index[c["path"]] = self._draft_key()
        with open(idx, "w") as f:
            json.dump(index, f)
        self.dirty = False
        if not quiet:
            self.tab.notify("Zwischenstand gespeichert.")

    def save_draft_click(self):
        self.save_draft()
        self.find_drafts()

    def find_drafts(self):
        """Gibt es zu dieser Datei einen gespeicherten Schnitt? → Karte „Zwischenstand“."""
        self.draft_file = None
        self.draft_card.set_visible(False)
        try:
            index = json.load(open(os.path.join(DRAFTS, "index.json")))
            key = index.get(self.sources[0]["path"]) if self.sources else None
            f = os.path.join(DRAFTS, f"{key}.json") if key else None
            if f and os.path.exists(f) and not (self.dirty is False and key == self._draft_key() and
                                                json.load(open(f)).get("items") == self.project_dict()["items"]):
                data = json.load(open(f))
                n = len(data.get("items", []))
                self.draft_file = f
                self.draft_lbl.set_label(f"Gespeichert {time.strftime('%d.%m. %H:%M', time.localtime(data.get('saved', 0)))}"
                                         f" · {len(data.get('sources', []))} Clips · {n} Stücke")
                self.draft_card.set_visible(True)
        except (OSError, ValueError):
            pass

    def load_draft(self, f=None):
        f = f or getattr(self, "draft_file", None)
        if not f:
            return
        try:
            data = json.load(open(f))
        except (OSError, ValueError):
            return self.tab.notify("Zwischenstand ließ sich nicht lesen.")
        err = cutedit.project_error(data)
        if err:
            return self.tab.notify("Zwischenstand ließ sich nicht lesen.")
        der = data.get("derived") or {}
        paths = [p if os.path.exists(p) else None for p in data["sources"]]
        if any(p is None and not (der.get(str(n)) or {}).get("text") for n, p in enumerate(paths)):
            return self.tab.notify("Nicht alle Dateien des Zwischenstands sind noch da.")
        self.load_data(data, paths)
        self.project_file = None
        self.tab.notify("Zwischenstand geladen.")

    def needs_ask(self):
        return bool(self.items) and self.dirty

    def ask_leave(self, proceed):
        """Beim Verlassen: Zwischenspeichern, verwerfen oder bleiben."""
        self.pause()
        if self.project_file:
            dlg = Gtk.AlertDialog(message="Änderungen am Projekt speichern?", detail=os.path.basename(self.project_file),
                                  buttons=["Abbrechen", "Verwerfen", "Speichern"], cancel_button=0, default_button=2)
        else:
            dlg = Gtk.AlertDialog(message="Schnitt zwischenspeichern?",
                                  detail="Zwischenspeichern: du kannst später hier weitermachen („Zuletzt bearbeitet“ oder "
                                         "Karte „Zwischenstand“). Als Projekt: eigene Datei, die du jederzeit öffnen kannst.",
                                  buttons=["Abbrechen", "Verwerfen", "Zwischenspeichern", "Als Projekt …"], cancel_button=0,
                                  default_button=2)

        def done(d, res):
            try:
                i = d.choose_finish(res)
            except GLib.Error:
                return
            if i == 3:
                return self.save_project_as(proceed)
            if i == 2 and self.project_file:
                return self.save_project(proceed)
            if i == 2:
                self.save_draft(quiet=True)
            if i in (1, 2):
                self.dirty = False
                proceed()
        dlg.choose(self.tab.win, None, done)

    # ================= Zeit / Spuren =================
    def recalc(self):
        self.fix_lanes()
        self.dur = max((i["pos"] + i["e"] - i["s"] for i in self.items), default=0.0)
        self._set_view(self.span / self.zoom)             # Maßstab bleibt: länger heißt scrollen, nicht stauchen
        if self.dur != getattr(self, "_dur_seen", None) and hasattr(self, "size_row"):
            self._dur_seen = self.dur                    # Längen-Warnung (Vorlage) und Zielgröße aktuell halten
            self.apply_project()
        used = tuple(sorted({i["src"] for i in self.items}))
        if used != self._used and hasattr(self, "clip_list"):   # Markierung „in Zeitleiste“ aktuell halten
            self._used = used
            self.refresh_clips()

    def lane_count(self):
        return sum(self.tracks)

    def lane_h(self):
        return LANE_H * self.lane_k

    def content_h(self):
        return int(RULER + self.lane_count() * (self.lane_h() + GAP) + 8 + SPARE)

    def lane_y(self, lane):
        return RULER + lane * (self.lane_h() + GAP)

    def lane_at(self, y):
        return int(max(0, min(self.lane_count() - 1, (y - RULER) // (self.lane_h() + GAP))))

    def length(self, it):
        return it["e"] - it["s"]

    def item_at(self, t, lane=None):
        """Stück an der Zeit t (auf der Spur lane, sonst das oberste)."""
        hits = [i for i in self.items if i["pos"] <= t < i["pos"] + self.length(i)
                and (lane is None or i["lane"] == lane) and not self.locked(i)]
        return min(hits, key=lambda i: i["lane"]) if hits else None

    def mark_dirty(self, undoable=True):
        self.dirty = True
        if undoable and self.redo_stack:
            self.redo_stack = []
            self.refresh_history()
        self.recalc()

    # ================= Abspielen =================
    def media_of(self, si, slot=0):
        """Player einer Quelle; slot 1 = zweiter Player, wenn ein Übergang dieselbe Quelle zweimal zeigt."""
        c = self.sources[si]
        key = MKEY[slot]
        play = c["play"]
        if slot >= 2:                                    # getrennter Ton: nur die Tonspur abspielen, kein zweites Video
            if "aplay" not in c:
                c["aplay"] = None
                player.playable(c["path"], "audio", lambda out, c=c: (c.update(aplay=out), c in self.sources and
                                                                      self.sync_players(self.playhead, force=True), False)[-1])
            play = c["aplay"]
        if c.get(key) is None and play:
            m = Gtk.MediaFile.new_for_filename(play)
            m.connect("notify::error", self.on_error)
            m.connect("notify::prepared", self._on_prepared)   # Sprünge vor dem Öffnen gehen verloren → nachholen
            c[key] = m
        return c.get(key)

    def _on_prepared(self, m, _):
        if m.is_prepared() and not self.playing:
            self._stage_key = None
            self.sync_players(self.playhead, force=True)

    def on_error(self, m, _):
        if m.get_error():
            self.tab.notify(f"Vorschau nicht möglich: {m.get_error().message[:80]}. Schneiden und Export gehen trotzdem.")

    def pause(self):
        self.stop()

    def stop(self):
        """Abspielen anhalten (Zeituhr aus, alle Player pausieren)."""
        if self._sh_id is not None:
            self.timeline.remove_tick_callback(self._sh_id)
            self._sh_id = None
        self.shuttle = 0
        if self._tick_id is not None:
            self.timeline.remove_tick_callback(self._tick_id)
            self._tick_id = None
        self.playing = False
        for si, slot in list(self._driving):
            m = self.sources[si].get(MKEY[slot]) if si < len(self.sources) else None
            if m:
                m.pause()
        self._driving = {}
        self.play_btn.set_label(I["play"])

    def toggle_play(self):
        if self.playing or self._sh_id is not None:
            return self.stop()
        if not self.items:
            return
        if self.playhead >= self.dur - 0.05:
            self.seek(0)
        self.playing = True
        self._T0 = self.playhead
        self._t0 = time.monotonic()
        self.play_btn.set_label(I["pause"])
        self.sync_players(self.playhead, force=True)
        self._tick_id = self.timeline.add_tick_callback(self._tick)

    def _tick(self, widget, clock):
        now = time.monotonic()
        T = self._T0 + (now - self._t0)
        # Uhr sanft ans laufende Video ziehen (GStreamer meldet die Position nur ~10×/s): kein Nachspringen per Seek
        slot = getattr(self, "cur_slot", 0)
        m = (self.sources[self.cur_src].get(MKEY[slot])
             if self.cur_src is not None and self.cur_src < len(self.sources) else None)
        iid = self._driving.get((self.cur_src, slot))
        it = next((i for i in self.items if i["id"] == iid), None) if iid else None
        ts = m.get_timestamp() if m else None
        if it and ts != getattr(self, "_last_ts", None) and m.get_playing() and not m.is_seeking():
            self._last_ts = ts
            off = it["pos"] + ts / 1e6 - it["s"] - T
            if abs(off) < 0.5:
                self._T0 += off * 0.3
                T += off * 0.3
                T = max(T, self.playhead)               # Abspielkopf läuft nie rückwärts
        if T >= self.dur:
            if self.loop and self.dur > 0:
                T = 0.0
                self._T0, self._t0 = 0.0, time.monotonic()
                self._driving_reset()
            else:
                self.playhead = self.dur
                self._tick_id = None                 # wir entfernen uns gleich selbst
                self.stop()
                self.update_time()
                self.ph_layer.queue_draw()
                return GLib.SOURCE_REMOVE
        self.playhead = T
        self.sync_players(T)
        if getattr(self, "_fx", None) or any(it.get("kf") for _, it in self.picture.layers):   # Bewegung, Übergänge
            self.picture.queue_draw()
            if self.fs:
                self.fs.pic.queue_draw()
        self.update_time()
        self.ph_layer.queue_draw()                    # nur der Abspielkopf, die Zeitleiste bleibt stehen
        self.keep_playhead_visible()
        return GLib.SOURCE_CONTINUE

    def _driving_reset(self):
        for si, slot in list(self._driving):
            m = self.sources[si].get(MKEY[slot])
            if m:
                m.pause()
        self._driving = {}

    def sync_players(self, T, force=False):
        """Alle Stücke unter dem Abspielkopf (in Übergängen auch das vorige/nächste): Player an die richtige Stelle,
        Lautstärke samt Blenden, sichtbare Ebenen mit Übergangs-Wirkung."""
        links = self.links()
        self._duck_step(T)
        alinks = self.alinks()
        seen = set()                                 # Stücke, deren Bild gerade dran ist (im Ton-Übergang läuft nur der Ton)
        plays = []                                   # (Stück, Quellzeit, Wirkung, Ton-Faktor)
        for it in self.items:
            lk = links.get(it["id"], {})
            din = lk["in"][1] if lk.get("in") else 0.0
            dout = lk["out"][1] if lk.get("out") else 0.0
            ln = self.length(it)
            apre, apost, awin = audio_fx(it, links, alinks, ln)
            img = self.shown(it) and it["pos"] - din / 2 <= T < it["pos"] + ln + dout / 2
            snd = self.heard(it) and it["pos"] - apre <= T < it["pos"] + ln + apost
            if img or snd:
                if img:
                    seen.add(it["id"])
                c = self.sources[it["src"]]
                local = max(0.0, min(it["s"] + (T - it["pos"]), max(0.0, (c["dur"] or 0) - 0.03)))
                fxs = item_fx(it, links, self.length, self.full_frame(it))
                plays.append((it, local, fx_at(fxs, T) if fxs and img else {}, fx_gain(awin, T) if snd else 0.0))
        plays.sort(key=lambda p: (p[0]["lane"], -p[0]["pos"]))    # oben zuerst; im Übergang das neue über dem alten
        # Plätze: wer schon einen Player hat, behält ihn (kein Ruckler am Ende eines Übergangs)
        old = {iid: key for key, iid in self._driving.items()}
        want = {}
        for it, local, fx, g in plays:
            key = old.get(it["id"])
            if key and key[0] == it["src"] and key not in want:
                want[key] = (it, local, fx, g)
        for it, local, fx, g in plays:
            if any(v[0] is it for v in want.values()):
                continue
            for slot in ((2, 3) if it.get("part") == "a" else (0, 1)):
                if (it["src"], slot) not in want:
                    want[(it["src"], slot)] = (it, local, fx, g)
                    break
        for key in list(self._driving):
            if key not in want or want[key][0]["id"] != self._driving[key]:
                m = self.sources[key[0]].get(MKEY[key[1]]) if key[0] < len(self.sources) else None
                if m:
                    m.pause()
                del self._driving[key]
        slot_of = {}
        vols = getattr(self, "_vols", None) or {}
        self._vols = vols
        for key, (it, local, fx, g) in want.items():
            slot_of[it["id"]] = key[1]
            m = self.media_of(*key)
            if m is None:
                continue
            c_ = self.sources[it["src"]]
            lev = min(1.0, 10 ** (level_gain(c_) / 20)) if self.proj.get("level") else 1.0
            duck = self._duck_now if not c_["has_video"] else 1.0
            vol = 0.0 if it.get("mute") else max(0.0, min(1.0, it.get("vol", 1.0) * g * lev * duck))
            if abs(vols.get(key, -1) - vol) > 0.015:          # nicht bei jedem Bild: das kostet GStreamer Zeit
                vols[key] = vol
                m.set_volume(vol)
            if self.playing:
                if self._driving.get(key) != it["id"] or force:
                    m.seek(int(local * 1e6))
                    m.play()
                    self._driving[key] = it["id"]
                    self._sought[key] = time.monotonic()
                elif m.is_seeking() or time.monotonic() - self._sought.get(key, 0) < 1.0:
                    pass                                 # Sprung läuft noch, die Zeit ist die alte: nochmal springen hielte ihn für immer an
                elif abs(m.get_timestamp() / 1e6 - local) > (1.0 if key == (self.cur_src, getattr(self, "cur_slot", 0)) else 0.45):
                    m.seek(int(local * 1e6))
                    self._sought[key] = time.monotonic()
            elif force or self._driving.get(key) != it["id"]:
                m.seek(int(local * 1e6))
                self._driving[key] = it["id"]
        self._fx = {it["id"]: fx for it, _l, fx, _g in plays if fx}
        active = [p[0] for p in plays if p[0]["id"] in slot_of]
        vids = [i for i in active if i["id"] in seen]       # oben zuerst
        vit = next((i for i in vids if not self.sources[i["src"]].get("img")), None)
        vsi = vit["src"] if vit else None
        self.cur_slot = slot_of.get(vit["id"], 0) if vit else 0
        vis = []                                       # sichtbare Ebenen: bis zum ersten deckenden Vollbild-Stück
        for it in vids:
            vis.append(it)
            fx = self._fx.get(it["id"], {})
            moving = fx.get("a", 1) < 0.999 or fx.get("z", 1) != 1 or fx.get("x", 0)
            if tf_identity(it) and not self.sources[it["src"]].get("img") and not self.sources[it["src"]].get("alpha") \
                    and not moving:
                break
        layers = []
        for it in reversed(vis):
            c = self.sources[it["src"]]
            if self._fx.get(it["id"], {}).get("a", 1) < 0.002 and "c" not in self._fx.get(it["id"], {}):
                continue                               # noch unsichtbar: nicht anmelden (nie gezeichnete Videos)
            pt = c.get("tex") if c.get("img") else self.media_of(it["src"], slot_of.get(it["id"], 0))
            if pt is not None:
                layers.append((pt, it))
        single = (len(vis) == 1 and vis[0] is vit and tf_identity(vit) and not self._fx and self.cur_slot == 0
                  and not vit.get("cc") and not vit.get("masks") and not self.sources[vit["src"]].get("alpha"))
        key = ("1", id(layers[0][0])) if single and layers else tuple((id(pt), it["id"], id(it.get("tf"))) for pt, it in layers)
        if vsi != self.cur_src or force or key != getattr(self, "_stage_key", None):
            self._stage_key = key
            self.cur_src = vsi
            m = self.media_of(vsi, self.cur_slot) if vsi is not None else None
            pics = ([self.picture] if not getattr(self, "_resizing", False) else []) + ([self.fs.pic] if self.fs else [])
            for pic in pics:
                pic.set_layers([] if single else layers)
                pic.set_paintable(m if single else (layers[-1][0] if layers else None))
            hint = [i for i in active if not self.has_v(i)]
            self.audio_hint.set_label("󰎈  " + os.path.basename(self.sources[hint[0]["src"]]["path"]) if hint and not vids else "")
            self.audio_hint.set_visible(bool(hint) and not vids)

    def seek(self, t):
        t = max(0.0, min(t, max(self.dur, 0.0)))
        self.playhead = t
        if self.playing:
            self._T0, self._t0 = t, time.monotonic()
            self.sync_players(t, force=True)
        else:
            self.sync_players(t, force=True)
        self.picture.queue_draw()
        if self.fs:
            self.fs.pic.queue_draw()
        if not self.playing and self.sel and self.sel.get("kf"):
            self.sync_tf_ui()                          # Regler zeigen den Wert an dieser Stelle
        self.update_time()
        self.timeline.queue_draw()
        self.ph_layer.queue_draw()

    def step(self, frames):
        self.stop()
        self.seek(self.playhead + frames / self.fps)

    def update_time(self):
        t = f"{fmt(self.playhead)} / {fmt(self.dur)}"
        if t != self.time_lbl.get_label():            # Neusetzen löst ein Neu-Layout aus – nur bei Änderung
            self.time_lbl.set_label(t)

    def shutdown(self):
        self.stop()
        for c in getattr(self, "sources", []):
            for k in MKEY:
                retire_media(c.get(k), self.picture)
                c[k] = None
        self.cur_src = None
        self._driving = {}
        if self.items and self.dirty:                       # nichts verlieren: still zwischenspeichern
            try:
                self.save_draft(quiet=True)
            except OSError:
                pass

    # ================= Bearbeiten =================
    def _state(self):
        return {"items": [dict(i) for i in self.items], "tracks": list(self.tracks), "flags": list(self.flags), "markers": [dict(m) for m in self.markers],
                "subs": json.loads(json.dumps(self.subs))}

    def save_undo(self, label="Bearbeiten"):
        self.push_undo(label, self._state())

    def push_undo(self, label, state):
        """Ein Verlaufsschritt: Name der Aktion + Zustand davor."""
        self.undo_stack.append({"label": label, "state": state})
        del self.undo_stack[:-100]
        self.redo_stack = []
        self.refresh_history()

    def _restore(self, state):
        sid = self.sel["id"] if self.sel else None
        self.items, self.markers, self.tracks = state["items"], state["markers"], list(state["tracks"])
        self.flags = list(state["flags"])
        if "subs" in state:
            self.subs = state["subs"]
            GLib.idle_add(lambda: (self.refresh_subs(), False)[-1])
        self.sel = next((i for i in self.items if i["id"] == sid and not self.locked(i)), None)
        self.picked = set()
        if self.sel:
            self.mark_sel = None

    def undo(self, quiet=False):
        if self.undo_stack:
            self.stop()
            e = self.undo_stack.pop()
            self.redo_stack.append({"label": e["label"], "state": self._state()})
            self._restore(e["state"])
            if not quiet:
                self._after_history()

    def redo(self, quiet=False):
        if self.redo_stack:
            self.stop()
            e = self.redo_stack.pop()
            self.undo_stack.append({"label": e["label"], "state": self._state()})
            self._restore(e["state"])
            if not quiet:
                self._after_history()
        elif not quiet:
            self.tab.notify("Nichts zu wiederholen.")

    def _after_history(self):
        self.sync_text_sources()
        self.mark_dirty(False)
        self.refresh_list()
        self.refresh_markers()
        self.refresh_history()
        self.update_time()
        self.seek(self.playhead)

    def history_goto(self, n):
        """Verlauf: Zustand nach n Aktionen herstellen (mehrfach rückgängig/wiederholen)."""
        while len(self.undo_stack) > n:
            self.undo(quiet=True)
        while len(self.undo_stack) < n and self.redo_stack:
            self.redo(quiet=True)
        self._after_history()

    def refresh_history(self):
        if not hasattr(self, "hist_box"):
            return
        while (w := self.hist_box.get_first_child()):
            self.hist_box.remove(w)
        done = [e["label"] for e in self.undo_stack]
        undone = [e["label"] for e in reversed(self.redo_stack)]
        rows = [(0, "Anfang", "done")] + [(i + 1, l, "done") for i, l in enumerate(done)] + \
               [(len(done) + i + 1, l, "undone") for i, l in enumerate(undone)]
        cur = len(done)
        first = max(0, min(cur - 8, len(rows) - 12))
        for n, label, kind in rows[first:first + 12]:
            b = Gtk.Button(label=("󰁔 " if n == cur else "   ") + label, halign=Gtk.Align.FILL)
            b.get_child().set_xalign(0)
            b.add_css_class("flat"); b.add_css_class("hist-row")
            b.add_css_class("now" if n == cur else kind)
            b.set_tooltip_text("Aktueller Stand" if n == cur else "Hierhin zurückspringen" if n < cur else "Wiederherstellen")
            b.connect("clicked", lambda *_, n=n: self.history_goto(n))
            self.hist_box.append(b)
        if len(rows) == 1:
            self.hist_box.append(self.note("Noch nichts bearbeitet. Jeder Schritt erscheint hier, ein Klick springt dorthin zurück."))

    # ----- Kopieren / Duplizieren / Springen
    def copy_sel(self):
        if not self.sel:
            return self.tab.notify("Erst ein Stück anklicken.")
        self.clipboard = dict(self.sel)
        self.tab.notify("Stück kopiert (Strg+V fügt am Abspielkopf ein).")

    def paste(self, at=None, lane=None):
        c = self.clipboard
        if not c:
            return self.tab.notify("Nichts kopiert.")
        self.stop()
        self.save_undo("Einfügen")
        it = self.new_item(c["src"], c["s"], c["e"], self.playhead if at is None else at,
                           c["lane"] if lane is None else lane)
        for k in ITEM_KEYS:
            if k in c and k != "grp":
                it[k] = c[k]
        lo, hi = self.zone(self.has_v(it))
        it["lane"] = max(lo, min(hi - 1, it["lane"]))
        if self.lane_locked(it["lane"]):                 # gesperrte Spur: auf eine neue daneben
            at = 0 if lo == 0 else hi
            if self.insert_lane(at, lo == 0):
                it["lane"] = at
        if it.get("txt"):
            self.sync_text_sources()                  # kopierter Text bekommt ein eigenes Bild
        it["pos"] = self.free_pos(it)
        self.sel = it
        self.mark_dirty()
        self.after_edit()
        self.show_item(it)

    def duplicate(self):
        it = self.sel
        if not it:
            return self.tab.notify("Erst ein Stück anklicken.")
        self.clipboard = dict(it)
        self.paste(at=it["pos"] + self.length(it), lane=it["lane"])

    def jump_edit(self, d):
        """Auf-/Ab-Taste: zum vorigen/nächsten Schnittpunkt springen."""
        pts = sorted({round(x, 4) for it in self.items for x in (it["pos"], it["pos"] + self.length(it))} | {0.0}
                     | {round(m["t"], 4) for m in self.markers})
        self.stop()
        if d > 0:
            nxt = [x for x in pts if x > self.playhead + 1e-3]
            self.seek(nxt[0] if nxt else self.dur)
        else:
            prv = [x for x in pts if x < self.playhead - 1e-3]
            self.seek(prv[-1] if prv else 0.0)
        self.keep_playhead_visible()

    def reset(self):
        """Alle Schnitte verwerfen: jede Quelle wieder ungeschnitten (Videos hintereinander, Musik darunter)."""
        if not self.sources:
            return
        self.stop()
        self.save_undo("Von vorne")
        self.items, self.sel, self.tracks, self.flags = [], None, [1, 1], ["", ""]
        for si, c in enumerate(self.sources):
            if c["has_video"]:
                self.new_item(si, 0.0, IMG_LEN if c.get("img") else c["dur"], self.lane_end(0), 0)
            else:
                self.new_item(si, 0.0, c["dur"], 0.0, self.free_lane_for_audio())
        self.mark_dirty()
        self.seek(0)
        self.refresh_list()
        self.tab.notify("Alle Schnitte verworfen (Strg+Z holt sie zurück).")

    def select(self, it):
        self.sel = it
        if it:
            self.mark_sel = None
        self.refresh_list()
        self.timeline.queue_draw()

    def split_item(self, it, T):
        """it an der Zeit T teilen; liefert das neue rechte Stück (oder None, wenn zu nah an einer Kante)."""
        if not (it["pos"] + 0.05 < T < it["pos"] + self.length(it) - 0.05):
            return None
        local = it["s"] + (T - it["pos"])
        new = dict(it, id=self._next_id, s=local, pos=T)
        for k in ("tin", "ain", "axf"):          # Anfang bleibt vorn, Ende hinten
            new.pop(k, None)
        for k in ("tout", "aout"):
            it.pop(k, None)
        self._next_id += 1
        it["e"] = local
        self.items.insert(self.items.index(it) + 1, new)
        return new

    def split(self, t=None, announce=False):
        """S / Knopf: das markierte Stück am Abspielkopf teilen, sonst alle Stücke unter dem Abspielkopf."""
        t = self.playhead if t is None else t
        if not self.items:
            if announce:
                self.tab.notify("Erst ein Video laden.")
            return None
        targets = [self.sel] if self.sel and self.sel["pos"] < t < self.sel["pos"] + self.length(self.sel) else \
            [i for i in self.items if i["pos"] < t < i["pos"] + self.length(i) and not self.locked(i)]
        targets = [i for i in targets if i["pos"] + 0.05 < t < i["pos"] + self.length(i) - 0.05]
        if not targets:
            if announce:
                self.tab.notify("Abspielkopf in ein Stück ziehen (nicht an eine Kante), dann schneiden.")
            return None
        self.save_undo("Teilen")
        new = None
        for it in targets:
            new = self.split_item(it, t) or new
        self.sel = new
        self.mark_dirty()
        self.refresh_list()
        self.timeline.queue_draw()
        return new

    def members(self, it):
        """Was zusammen bewegt/gelöscht wird: die Gruppe des Stücks, sonst Stück + Mehrfachauswahl."""
        if it.get("grp"):
            return [o for o in self.items if o.get("grp") == it["grp"]]
        if it is self.sel and self.picked:
            return [it] + [o for o in self.items if o["id"] in self.picked and o is not it]
        return [it]

    def delete_sel(self, ripple=False):
        """Löschen: Stück (samt Gruppe/Auswahl) weg, die Lücke bleibt. ripple=True → Entfernen: Folgendes rückt nach."""
        it = self.sel
        if it is None:
            if ripple:
                return self.close_gap()
            return self.tab.notify("Erst ein Stück anklicken.")
        gone = self.members(it)
        if any(self.locked(o) for o in gone):
            return self.tab.notify("Ein Stück der Gruppe liegt auf einer gesperrten Spur.")
        if len(gone) >= len(self.items):
            return self.tab.notify("Mindestens ein Stück muss bleiben.")
        self.stop()
        self.save_undo("Entfernen" if ripple else "Löschen")
        for o in gone:
            self.items.remove(o)
        if ripple:                                       # je Spur von rechts nach links nachrücken
            for o in sorted(gone, key=lambda o: -o["pos"]):
                ln, end = self.length(o), o["pos"] + self.length(o)
                for x in self.items:
                    if x["lane"] == o["lane"] and x["pos"] >= end - 1e-6:
                        x["pos"] = max(0.0, x["pos"] - ln)
        self.sel, self.picked = None, set()
        self.mark_dirty()
        self.refresh_list()
        self.seek(min(self.playhead, self.dur))

    def remove_sel(self):
        self.delete_sel(ripple=True)

    def close_gap(self):
        """Ohne Auswahl: die Lücke unter dem Abspielkopf (oberste Spur mit Lücke) schließen."""
        T = self.playhead
        for lane in range(self.lane_count()):
            if self.lane_locked(lane) or any(self.locked(i) for i in self.items if i["lane"] == lane):
                continue
            on = sorted((i for i in self.items if i["lane"] == lane), key=lambda i: i["pos"])
            if any(i["pos"] <= T < i["pos"] + self.length(i) for i in on):
                continue
            after = [i for i in on if i["pos"] > T]
            if not after:
                continue
            start = max([i["pos"] + self.length(i) for i in on if i["pos"] + self.length(i) <= T] + [0.0])
            gap = after[0]["pos"] - start
            if gap < 1e-3:
                continue
            self.stop()
            self.save_undo("Lücke schließen")
            for i in after:
                i["pos"] -= gap
            self.mark_dirty()
            self.after_edit()
            return self.tab.notify(f"Lücke von {fmt(gap)} geschlossen.")
        self.tab.notify("Erst ein Stück anklicken – oder den Abspielkopf in eine Lücke stellen.")

    def group_sel(self):
        if not self.sel:
            return self.tab.notify("Erst Stücke markieren: anklicken, weitere mit Umschalt+Klick.")
        g = [self.sel] + [o for o in self.items if o["id"] in self.picked and o is not self.sel]
        for o in list(g):                                # bestehende Gruppen ganz übernehmen
            if o.get("grp"):
                g += [x for x in self.items if x.get("grp") == o["grp"] and x not in g]
        if len(g) < 2:
            return self.tab.notify("Mit Umschalt+Klick weitere Stücke dazunehmen, dann gruppieren.")
        self.save_undo("Gruppieren")
        for o in g:
            o["grp"] = self._next_grp
        self._next_grp += 1
        self.picked = set()
        self.mark_dirty()
        self.refresh_list()
        self.tab.notify(f"{len(g)} Stücke gruppiert – sie bewegen sich jetzt zusammen.")

    def ungroup_sel(self):
        it = self.sel
        if not it or not it.get("grp"):
            return self.tab.notify("Das markierte Stück ist in keiner Gruppe.")
        self.save_undo("Gruppe lösen")
        for o in self.items:
            if o.get("grp") == it["grp"]:
                del o["grp"]
        self.mark_dirty()
        self.refresh_list()

    def toggle_marker(self):
        tol = 2 / self.fps
        hit = next((m for m in self.markers if abs(m["t"] - self.playhead) <= tol), None)
        self.save_undo("Marker entfernen" if hit else "Marker setzen")
        if hit:
            self.markers.remove(hit)
        else:
            mid = max([m["id"] for m in self.markers] + [0]) + 1
            self.markers.append({"id": mid, "t": self.playhead, "name": f"Marker {mid}"})
            self.markers.sort(key=lambda m: m["t"])
        self.dirty = True
        self.refresh_markers()
        self.timeline.queue_draw()

    def refresh_markers(self):
        if not hasattr(self, "marker_box"):
            return
        while (w := self.marker_box.get_first_child()):
            self.marker_box.remove(w)
        self.marker_card.set_visible(bool(self.markers))
        for m in self.markers:
            row = Gtk.Box(spacing=6)
            row.append(self.button(fmt(m["t"]), lambda m=m: (self.stop(), self.select_marker(m), self.seek(m["t"]), self.keep_playhead_visible()),
                                   "Hinspringen"))
            e = Gtk.Entry(text=m["name"], hexpand=True)
            e.add_css_class("pb")

            def rename(entry, m=m):
                m["name"] = entry.get_text()
                self.dirty = True
                self.timeline.queue_draw()
            e.connect("changed", rename)
            row.append(e)
            row.append(self.button("󰅖", lambda m=m: self.delete_marker(m), "Marker entfernen"))
            self.marker_box.append(row)

    def _under_playhead(self):
        if self.sel and self.sel["pos"] < self.playhead < self.sel["pos"] + self.length(self.sel):
            return self.sel
        return self.item_at(self.playhead)

    def trim_start(self):
        """Alles vor dem Abspielkopf (im Stück) entfernen."""
        it = self._under_playhead()
        if not it:
            return
        cut = self.playhead - it["pos"]
        if cut < 0.05 or self.length(it) - cut < MIN_LEN:
            return
        self.save_undo("Anfang hier")
        it["s"] += cut
        it["pos"] = self.playhead
        self.mark_dirty()
        self.refresh_list()
        self.timeline.queue_draw()

    def trim_end(self):
        """Alles nach dem Abspielkopf (im Stück) entfernen."""
        it = self._under_playhead()
        if not it:
            return
        keep = self.playhead - it["pos"]
        if keep < MIN_LEN or self.length(it) - keep < 0.05:
            return
        self.save_undo("Ende hier")
        it["e"] = it["s"] + keep
        self.mark_dirty()
        self.refresh_list()
        self.timeline.queue_draw()

    def _set_clip(self, key, val):
        if self._vol_lock or not self.sel:
            return
        if self.sel.get(key, 1.0 if key == "vol" else False) == val:
            return
        if getattr(self, "_vol_it", None) is not self.sel or key == "mute":
            self.save_undo("Stumm" if key == "mute" else "Lautstärke")   # ein Undo-Schritt je Regler-Zug
            self._vol_it = self.sel
        self.sel[key] = val
        self.dirty = True
        if key == "mute":
            self._vol_it = None
        self.sync_players(self.playhead)                      # nur die Lautstärke: kein Sprung im Video
        self.timeline.queue_draw()

    def _sync_clip_ui(self):
        it = self.sel
        self._vol_lock = True
        self._vol_it = None
        has = bool(it) and self.has_a(it)
        self.vol_row.set_sensitive(has)
        self.mute_btn.set_active(bool(it and it.get("mute")))
        self.vol_scale.set_value(100 * (it.get("vol", 1.0) if it else 1.0))
        self._vol_lock = False

    def refresh_list(self):
        self._sync_clip_ui()
        self.sync_tf_ui()
        self.sync_tempo_ui()
        self.sync_trans_ui()
        self.sync_ton_ui()
        self.sync_cc_ui()
        self.sync_text_ui()
        self.sync_mask_ui()
        self.picture.queue_draw()
        lanes = self.lane_count()
        n = len(self.items)
        it = self.sel
        sel = (f"Markiert: {self.src_label(self.sources[it['src']])}, {fmt(it['pos'])} – "
               f"{fmt(it['pos'] + self.length(it))} (Spur {self.lane_name(it['lane'])})") if it else "Kein Stück markiert – eins anklicken."
        self.result_lbl.set_label(f"Länge {fmt(self.dur)} · {n} Stück{'e' if n != 1 else ''}\n" + sel
                                  + ("\nTipp: Stücke nach oben oder unten ziehen – neue Spuren entstehen von selbst"
                                     if 0 < n < 3 and lanes < 3 else ""))
        self.timeline.queue_draw()
        self.heads.queue_draw()

    def set_tool(self, key):
        self.tool = key
        if hasattr(self, "timeline"):
            self.timeline.set_cursor_from_name("crosshair" if key == "cut" else "default")
            self.timeline.queue_draw()

    # ================= Zeitleiste =================
    def resize_timeline(self):
        self.heads.queue_draw()
        w = max(200, self.tl_scroll.get_width() - 4)
        self.timeline.set_content_width(int(w * self.zoom))
        self.timeline.set_content_height(max(self.tl_h - 14, self.content_h()))
        self.timeline.queue_draw()

    def _tl_w(self):
        """Breite der Zeitleiste – sofort nach einer Änderung, nicht erst nach dem nächsten Layout."""
        return max(self.timeline.get_content_width(), int(self.tl_scroll.get_hadjustment().get_page_size()))

    def _scroll_edge(self):
        """Beim Ziehen am linken/rechten Rand weiterscrollen; rechts wächst die Zeitleiste mit."""
        d = self._drag
        ha = self.tl_scroll.get_hadjustment()
        page = ha.get_page_size()
        over = 0
        if d and "vx" in d:
            over = min(0, d["vx"] - EDGE_SCROLL) or max(0, d["vx"] - page + EDGE_SCROLL)
        if not over or (over < 0 and ha.get_value() <= 0):
            self._edge_id = None
            return False
        new = ha.get_value() + max(-40, min(40, over * 0.6))
        if d["mode"] == "move" and new + page > ha.get_upper() and self.span < self._fit_span() * 4:
            view = self.span / self.zoom
            self.span += view * 0.1
            self.zoom = self.span / view
            self.resize_timeline()
            ha.set_upper(max(ha.get_upper(), self.timeline.get_content_width()))
        ha.set_value(max(0.0, min(new, ha.get_upper() - page)))
        self.drag_to(d["vx"] + ha.get_value(), d["vy"] + self._vy())
        return True

    def show_item(self, it):
        """Ansicht zu einem Stück rollen, falls es nicht zu sehen ist."""
        self.resize_timeline()
        ha, va = self.tl_scroll.get_hadjustment(), self.tl_scroll.get_vadjustment()
        ha.set_upper(max(ha.get_upper(), self._tl_w()))  # sofort, sonst klemmt der Wert am alten Ende
        va.set_upper(max(va.get_upper(), self.timeline.get_content_height()))
        xa, xb, page = self.x_of(it["pos"]), self.x_of(it["pos"] + self.length(it)), ha.get_page_size()
        if xa < ha.get_value() or (xb > ha.get_value() + page and xa > ha.get_value() + page * 0.5):
            ha.set_value(max(0.0, min(xa - page * 0.15, ha.get_upper() - page)))
        y = self.lane_y(it["lane"])
        if y - RULER < va.get_value():
            va.set_value(y - RULER)
        elif y + self.lane_h() > va.get_value() + va.get_page_size():
            va.set_value(y + self.lane_h() - va.get_page_size())

    def _view_w(self):
        return max(200, self.tl_scroll.get_width() - 4)

    def set_zoom(self, z, anchor=None):
        """Zoomen; die Zeit unter anchor (x im sichtbaren Ausschnitt) bleibt an ihrer Stelle (Standard: Abspielkopf, sonst Mitte)."""
        adj = self.tl_scroll.get_hadjustment()
        vw = self._view_w()
        old_w = max(vw, self.timeline.get_width())
        if anchor is None:
            px = 8 + (old_w - 16) * (self.playhead / self.span if self.span else 0) - adj.get_value()
            anchor = px if 0 <= px <= vw else vw / 2
        t = (adj.get_value() + anchor - 8) / max(1, old_w - 16) * self.span      # Zeit unter dem Anker
        self._set_view(self.span / max(1e-3, float(z)))
        new_w = int(vw * self.zoom)
        adj.set_upper(max(new_w, vw))                    # sofort, sonst klemmt der Wert am alten Ende
        adj.set_value(max(0.0, min(t / self.span * (new_w - 16) + 8 - anchor, max(new_w, vw) - adj.get_page_size())))
        self.timeline.queue_draw()

    def _fit_span(self):
        return max(10.0, self.dur * 1.12)

    def _set_view(self, view):
        """Sichtbare Sekunden festlegen; span = ganze Breite der Zeitleiste, zoom = ganze Breite : Fenster."""
        fit = self._fit_span()
        view = max(fit / MAX_ZOOM, min(fit * 8, view))
        self.span = max(fit, view)
        self.zoom = self.span / view
        if hasattr(self, "tl_scroll"):
            self._zlock = True
            self.zoom_scale.set_value(math.log2(fit / view))
            self._zlock = False
            self.resize_timeline()

    def zoom_fit(self):
        self.set_zoom(self.span / self._fit_span())
        self.tl_scroll.get_hadjustment().set_value(0)

    def zoom_sel(self):
        """Markiertes Stück (sonst ganzen Schnitt) bildfüllend zeigen."""
        it = self.sel
        if not it:
            return self.zoom_fit()
        a, b = it["pos"], it["pos"] + self.length(it)
        z = self.span / max(0.2, (b - a) * 1.15)
        self.set_zoom(z, 0)
        adj = self.tl_scroll.get_hadjustment()
        adj.set_value(max(0, self.x_of(a) - self._view_w() * 0.075))

    def on_pinch(self, g, scale):
        ok, cx, cy = g.get_bounding_box_center()
        adj = self.tl_scroll.get_hadjustment()
        self.set_zoom(self.span * scale / getattr(self, "_pv0", self.span / self.zoom), (cx - adj.get_value()) if ok else None)

    def on_pan(self, g, dx, dy):
        self.scroll_to(self._pan0[0] - dx, self._pan0[1] - dy)

    def scroll_to(self, h, v):
        """Zeitleiste verschieben – nur so weit, wie dort Stücke liegen (beim Ziehen frei)."""
        ha, va = self.tl_scroll.get_hadjustment(), self.tl_scroll.get_vadjustment()
        hmax, vmax = ha.get_upper() - ha.get_page_size(), va.get_upper() - va.get_page_size()
        if not self._drag:
            hmax = min(hmax, max(0.0, self.x_of(self.dur) + 60 - ha.get_page_size()))
            low = self.lane_count() - 1
            vmax = min(vmax, max(0.0, self.lane_y(low) + self.lane_h() + 6 - va.get_page_size()))
        # wer (per Leiste, Zoom) schon weiter ist, wird nicht zurückgerissen, kommt aber nicht noch weiter
        ha.set_value(max(0.0, min(h, max(hmax, min(h, ha.get_value())))))
        va.set_value(max(0.0, min(v, max(vmax, min(v, va.get_value())))))

    def _vy(self):
        return self.tl_scroll.get_vadjustment().get_value()

    def x_of(self, t):
        w = self._tl_w()
        return 8 + (w - 16) * (t / self.span if self.span else 0)

    def t_of(self, x):
        w = self._tl_w()
        return max(0.0, x - 8) / max(1, w - 16) * self.span

    def keep_playhead_visible(self, force=False):
        adj = self.tl_scroll.get_hadjustment()
        x = self.x_of(self.playhead)
        if force or x < adj.get_value() or x > adj.get_value() + adj.get_page_size() - 20:
            adj.set_value(max(0, x - adj.get_page_size() / 3))

    def accent(self):
        import re
        try:
            import istheme
            m = re.search(r"@define-color color9 (#[0-9a-fA-F]{6})", istheme.resolve()[0])
            hx = m.group(1)
            return tuple(int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
        except (OSError, AttributeError, ImportError):
            return (1.0, 0.71, 0.56)

    def draw_timeline(self, area, cr, w, h):
        acc = self._acc = self.accent()
        x0, x1 = 8, w - 8
        adj = self.tl_scroll.get_hadjustment()
        vis0 = adj.get_value()
        vis1 = vis0 + (adj.get_page_size() or w)
        self._vis = (vis0, vis1)
        vy = self._vy()                                # Lineal bleibt beim Scrollen oben stehen
        cr.save()
        cr.rectangle(vis0, vy + RULER, vis1 - vis0, h)
        cr.clip()
        lh = self.lane_h()
        for lane in range(self.lane_count()):          # Spuren als leichte Streifen
            y = self.lane_y(lane)
            cr.set_source_rgba(1, 1, 1, 0.045 if lane % 2 == 0 else 0.025)
            cr.rectangle(x0, y, x1 - x0, lh)
            cr.fill()
        cr.set_source_rgba(*acc, 0.35)                  # Grenze Bild | Ton
        cr.rectangle(x0, self.lane_y(self.tracks[0]) - GAP / 2 - 0.5, x1 - x0, 1)
        cr.fill()
        self._links_draw, self._alinks_draw = self.links(), self.alinks()
        for it in self.items:
            self.draw_item(cr, it, lh, acc)
            if self.alane(it) is not None:
                self.draw_item(cr, it, lh, acc, linked=True)
        for lane in range(self.lane_count()):           # ausgeschaltete Spuren abgedunkelt, gesperrte schraffiert
            y = self.lane_y(lane)
            if self.lane_off(lane):
                cr.set_source_rgba(0, 0, 0, 0.55)
                cr.rectangle(vis0, y, vis1 - vis0, lh)
                cr.fill()
            if self.lane_locked(lane):
                cr.save()
                cr.rectangle(vis0, y, vis1 - vis0, lh)
                cr.clip()
                cr.set_source_rgba(0, 0, 0, 0.4)
                cr.set_line_width(3)
                for x in range(int(vis0 // 14) * 14 - int(lh) - 14, int(vis1) + 14, 14):
                    cr.move_to(x, y + lh)
                    cr.line_to(x + lh, y)
                cr.stroke()
                cr.restore()
        if self._hover_edge:                            # Kante unter dem Zeiger: anklickbar für Übergänge
            it = next((i for i in self.items if i["id"] == self._hover_edge[0]), None)
            if it:
                xe = self.x_of(it["pos"] + (self.length(it) if self._hover_edge[1] == "r" else 0))
                ye = self.lane_y(self._hover_edge[2])
                cr.set_source_rgba(*acc, 1)
                cr.rectangle(xe - 1.5, ye, 3, lh)
                cr.fill()
                cr.arc(xe, ye + lh / 2, 8, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(0, 0, 0, 0.9)
                cr.rectangle(xe - 4, ye + lh / 2 - 1, 8, 2)
                cr.rectangle(xe - 1, ye + lh / 2 - 4, 2, 8)
                cr.fill()
        if self._hover_x is not None and self.tool == "cut" and self.item_at(self.t_of(self._hover_x)):
            hx = self._hover_snap if self._hover_snap is not None else self._hover_x
            cr.set_source_rgba(1, 1, 1, 0.8)           # Schnittlinie unter dem Zeiger (magnetisch)
            cr.set_dash([4.0, 3.0])
            cr.set_line_width(1)
            cr.move_to(hx + 0.5, RULER)
            cr.line_to(hx + 0.5, h)
            cr.stroke()
            cr.set_dash([])
        cr.restore()
        cr.save()
        cr.translate(0, vy)
        # Zeitlineal
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_font_size(10)
        px_per_s = (x1 - x0) / self.span
        step = next((s for s in (0.04, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600) if s * px_per_s > 70), 3600)
        t = max(0.0, math.floor(max(0.0, vis0 - 80 - x0) / px_per_s / step) * step)
        while t <= self.span and self.x_of(t) < vis1 + 80:
            x = self.x_of(t)
            cr.rectangle(x, RULER - 7, 1, 7)
            cr.fill()
            cr.move_to(x + 3, RULER - 9)
            cr.show_text(fmt(t, step < 1))
            t += step
        if self.subs.get("on") and self.subs.get("cues"):    # Untertitel: schmale Balken unter dem Lineal
            cr.set_source_rgba(*acc, 0.75)
            for c_ in self.subs["cues"]:
                xa_, xb_ = self.x_of(c_["t0"]), self.x_of(c_["t1"])
                if xb_ > vis0 - 10 and xa_ < vis1 + 10:
                    cr.rectangle(xa_, RULER - 4, max(1.0, xb_ - xa_ - 1), 3)
            cr.fill()
        for m in self.markers:                          # Marker: Fähnchen im Lineal, feine Linie durch die Spuren
            x = self.x_of(m["t"])
            on = m["id"] == self.mark_sel
            r, g, b_ = acc if on else (1.0, 0.78, 0.2)
            cr.set_source_rgba(r, g, b_, 0.9 if on else 0.35)
            cr.rectangle(x - (1 if on else 0.5), RULER, 2 if on else 1, h - RULER)
            cr.fill()
            k = 7 if on else 5
            cr.set_source_rgba(r, g, b_, 1)
            cr.move_to(x - k, 0); cr.line_to(x + k, 0); cr.line_to(x + k, 8); cr.line_to(x, 13); cr.line_to(x - k, 8)
            cr.close_path()
            cr.fill()
            if m.get("name"):
                cr.set_font_size(10)
                cr.move_to(x + 9, 10)
                cr.show_text(m["name"][:24])
        if self.cover_t is not None:                     # Titelbild: kleines Bild-Symbol im Lineal
            x = self.x_of(self.cover_t)
            cr.set_source_rgba(*acc, 1)
            cr.rectangle(x - 5, 2, 10, 8)
            cr.fill()
            cr.set_source_rgba(0, 0, 0, 0.8)
            cr.rectangle(x - 3, 4, 6, 4)
            cr.fill()
        guide = self._snap_x if self._snap_x is not None else self._hover_snap if self.tool != "cut" else None
        if guide is not None:                           # magnetische Führungslinie
            cr.set_source_rgba(*acc, 0.9 if self._snap_x is not None else 0.5)
            cr.rectangle(guide - 0.5, RULER - 4, 1, h - RULER + 4)
            cr.fill()
        cr.restore()

    HEAD_BTNS = (("m", 28), ("s", 50), ("l", 72))        # Schalter und ihr x im Spurkopf

    def head_at(self, x, y):
        """(Spur, Schalter) unter dem Zeiger im Spurkopf oder None."""
        lane = int((y + self._vy() - RULER) // (self.lane_h() + GAP))
        key = next((k for k, bx in self.HEAD_BTNS if bx <= x < bx + 22), None)
        return (lane, key) if y >= RULER and 0 <= lane < self.lane_count() and key and self.items else None

    def head_tooltip(self, w, x, y, kb, tip):
        hit = self.head_at(x, y)
        if not hit:
            return False
        video = hit[0] < self.tracks[0]
        tip.set_text({"m": "Spur ausblenden" if video else "Spur stumm", "l": "Spur sperren",
                      "s": "Nur diese Bildspur zeigen" if video else "Nur diese Tonspur hören (solo)"}[hit[1]])
        return True

    def draw_heads(self, area, cr, w, h):
        from gi.repository import Pango, PangoCairo
        acc = getattr(self, "_acc", None) or self.accent()
        lay = PangoCairo.create_layout(cr)
        cr.rectangle(0, RULER, w, h - RULER)
        cr.clip()
        lh = self.lane_h()

        def text(t, x, cy, px, rgba):
            f = self.get_pango_context().get_font_description().copy()
            f.set_absolute_size(px * Pango.SCALE)
            lay.set_font_description(f)
            lay.set_text(t, -1)
            tw, th = lay.get_pixel_size()
            cr.set_source_rgba(*rgba)
            cr.move_to(x - tw / 2, cy - th / 2)
            PangoCairo.show_layout(cr, lay)
        for lane in range(self.lane_count() if self.items else 0):
            y = self.lane_y(lane) - self._vy()
            cy, f, video = y + lh / 2, self.flags[lane] if lane < len(self.flags) else "", lane < self.tracks[0]
            cr.set_source_rgba(1, 1, 1, 0.05)
            cr.rectangle(0, y, w - 4, lh)
            cr.fill()
            text(self.lane_name(lane), 14, cy, 11, (1, 1, 1, 0.45 if self.lane_off(lane) else 0.9))
            icons = {"m": ("󰈉" if "m" in f else "󰈈") if video else (I["mute"] if "m" in f else I["vol"]), "s": "S",
                     "l": "󰌾" if "l" in f else "󰌿"}
            for k, bx in self.HEAD_BTNS:
                on = k in f
                if on:
                    cr.set_source_rgba(*acc, 0.9)
                    cr.rectangle(bx + 1, cy - 9, 20, 18)
                    cr.fill()
                text(icons[k], bx + 11, cy, 12, (0, 0, 0, 0.9) if on else (1, 1, 1, 0.5))

    def draw_playhead(self, area, cr, w, h):
        acc = getattr(self, "_acc", None) or self.accent()
        x, vy = self.x_of(self.playhead), self._vy()
        cr.set_source_rgba(*acc, 1)
        cr.rectangle(x - 1, vy + 2, 2, h - 4)
        cr.fill()
        cr.move_to(x - 6, vy + 2)
        cr.line_to(x + 6, vy + 2)
        cr.line_to(x, vy + 10)
        cr.close_path()
        cr.fill()

    def draw_wave(self, cr, it, src, xa, xb, y, wh, acc):
        """Tonspur: Höhe = wirklich hörbare Lautstärke (Regler, „gleich laut“, Blenden eingerechnet), Rot = übersteuert."""
        import numpy as np
        peak, rms = src["wave"]
        x0, x1 = int(max(xa, self._vis[0])), int(min(xb, self._vis[1])) + 1
        if x1 <= x0 or wh < 2:
            return
        T = it["pos"] + (np.arange(x0, x1) - xa) / max(1e-9, xb - xa) * self.length(it)
        idx = np.clip(((T - it["pos"] + it["s"]) * 100).astype(int), 0, len(peak) - 1)
        end = min(len(peak), int(idx[-1]) + max(1, int(idx[-1] - idx[0]) // max(1, len(idx))) + 1)
        g = 0.0 if it.get("mute") else it.get("vol", 1.0)
        if self.proj.get("level"):
            g *= 10 ** (level_gain(src) / 20)
        gain = np.full(len(T), g)
        wins = audio_fx(it, self._links_draw, self._alinks_draw, self.length(it))[2]
        for t0, d, _f, _r, role in wins:
            p = np.clip((T - t0) / d, 0, 1) * math.pi / 2
            gain *= np.cos(p) if role in ("out", "fout") else np.sin(p)
        pk = np.maximum.reduceat(peak[:end], idx) * gain
        rm = np.maximum.reduceat(rms[:end], idx) * gain
        base = y + wh
        for vals, alpha in ((pk, 0.4), (rm, 0.95)):
            cr.set_source_rgba(*acc, alpha)
            hs = np.sqrt(np.clip(vals, 0, 1)) * (wh - 1)
            for x, hh in zip(range(x0, x1), hs.tolist()):
                if hh > 0.3:
                    cr.rectangle(x, base - hh, 1, hh)
            cr.fill()
        hot = np.nonzero(pk > 1.0)[0]
        if len(hot):
            cr.set_source_rgba(1, 0.25, 0.2, 1)
            for k in hot.tolist():
                cr.rectangle(x0 + k, y, 1, 3)
            cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.8)                           # Ton-Blenden als Linie
        cr.set_line_width(1.2)
        for t0, d, _f, _r, role in wins:
            up = role in ("in", "fin")
            cr.move_to(self.x_of(t0), base if up else y)
            cr.line_to(self.x_of(t0 + d), y if up else base)
        cr.stroke()

    def draw_item(self, cr, it, lh, acc, linked=False):
        """Ein Stück auf seiner Spur; linked = sein verknüpfter Ton auf der Tonspur."""
        src = self.sources[it["src"]]
        xa, xb = self.x_of(it["pos"]), self.x_of(it["pos"] + self.length(it))
        y = self.lane_y(it["alane"] if linked else it["lane"])
        wpx = xb - xa
        if wpx < 1 or xb < self._vis[0] or xa > self._vis[1]:
            return
        hv = self.has_v(it) and not linked
        ha = self.has_a(it) and not hv
        cr.save()
        cr.rectangle(xa, y, wpx, lh)
        cr.clip()
        cr.set_source_rgba(1, 1, 1, 0.10 if hv else 0.14)
        cr.paint()
        th = 0 if ha else lh
        wh = lh - th
        if src["thumbs"] and src.get("img"):               # Bild: Vorschau wiederholt
            sh = src["thumbs"].get_height()
            cr.save()
            cr.rectangle(xa, y, wpx, th)
            cr.clip()
            cr.translate(xa, y)
            cr.scale(th / sh, th / sh)
            cr.set_source_surface(src["thumbs"], 0, 0)
            cr.get_source().set_extend(cairo.EXTEND_REPEAT)
            cr.paint()
            cr.restore()
        elif hv and src["thumbs"] and src["dur"]:
            sw, sh = src["thumbs"].get_width(), src["thumbs"].get_height()
            scale_x = wpx / ((it["e"] - it["s"]) / src["dur"] * sw)
            cr.save()
            cr.rectangle(xa, y, wpx, th)
            cr.clip()
            cr.translate(xa - it["s"] / src["dur"] * sw * scale_x, y)
            cr.scale(scale_x, th / sh)
            cr.set_source_surface(src["thumbs"], 0, 0)
            cr.get_source().set_filter(cairo.FILTER_FAST)
            cr.paint()
            cr.restore()
        if ha and src["wave"] and src["dur"]:
            self.draw_wave(cr, it, src, xa, xb, y + th, wh, acc)
        if ha and (it.get("mute") or abs(it.get("vol", 1.0) - 1.0) > 0.005):
            cr.set_source_rgba(0, 0, 0, 0.35 if it.get("mute") else 0.0)
            cr.rectangle(xa, y + th, wpx, wh)
            cr.fill()
            cr.set_font_size(10)
            tag = "stumm" if it.get("mute") else f"{int(it['vol'] * 100)} %"
            cr.set_source_rgba(1, 1, 1, 0.9)
            cr.move_to(xa + 26, y + lh - 4)
            cr.show_text(tag)
        if wpx > 46 and lh > 30:                                 # Name
            cr.set_font_size(10)
            label = ("Ton: " if linked or it.get("part") == "a" else "") + self.src_label(src, it)
            cr.set_source_rgba(0, 0, 0, 0.75)
            cr.move_to(xa + 5, y + 12)
            cr.show_text(label)
            cr.set_source_rgba(1, 1, 1, 0.95)
            cr.move_to(xa + 4, y + 11)
            cr.show_text(label)
        cr.restore()
        cr.set_source_rgba(1, 1, 1, 0.55)                          # Rahmen
        cr.set_line_width(1)
        cr.rectangle(xa + 0.5, y + 0.5, wpx - 1, lh - 1)
        cr.stroke()
        lk = getattr(self, "_links_draw", {}).get(it["id"], {})
        if lk.get("in") and not linked:                            # Übergang: Fliege über der Schnittkante
            _a, d, typ = lk["in"]
            x0, x1 = self.x_of(it["pos"] - d / 2), self.x_of(it["pos"] + d / 2)
            cr.set_source_rgba(1, 1, 1, 0.85)
            yb = y + lh - 2
            cr.move_to(x0, y + 2); cr.line_to(x1, yb); cr.line_to(x1, y + 2); cr.line_to(x0, yb)
            cr.close_path()
            cr.fill()
        elif it.get("tin") and hv:                                 # Einblenden: Dreieck am Anfang
            d = min(it["tin"]["d"], self.length(it))
            cr.set_source_rgba(1, 1, 1, 0.7)
            cr.move_to(xa, y); cr.line_to(self.x_of(it["pos"] + d), y); cr.line_to(xa, y + th)
            cr.close_path()
            cr.fill()
        if it.get("tout") and hv and not lk.get("out"):                   # Ausblenden: Dreieck am Ende
            d = min(it["tout"]["d"], self.length(it))
            cr.set_source_rgba(1, 1, 1, 0.7)
            cr.move_to(xb, y); cr.line_to(self.x_of(it["pos"] + self.length(it) - d), y); cr.line_to(xb, y + th)
            cr.close_path()
            cr.fill()
        if ha and src.get("beats") and wpx > 20:                         # Beats: feine Striche oben im Musik-Stück
            cr.set_source_rgba(1.0, 0.8, 0.2, 0.75)
            for t in src["beats"]:
                if it["s"] <= t <= it["e"]:
                    x = self.x_of(it["pos"] + t - it["s"])
                    cr.rectangle(x - 0.5, y + 1, 1, 6)
            cr.fill()
        if ha and (it.get("nr") or it.get("wind")):                          # Rauschfilter: kleines Symbol
            cr.set_font_size(10)
            cr.set_source_rgba(1, 1, 1, 0.9)
            cr.move_to(xa + 4, y + lh - 4)
            cr.show_text("󰕾")
        if it.get("kf") and not linked:                            # Keyframes: kleine Rauten unten im Stück
            for t in self.kf_times(it):
                x = self.x_of(t)
                cy = y + lh - 6
                cr.move_to(x, cy - 4); cr.line_to(x + 4, cy); cr.line_to(x, cy + 4); cr.line_to(x - 4, cy); cr.close_path()
                cr.set_source_rgba(1.0, 0.8, 0.2, 1 if it is self.sel else 0.7)
                cr.fill_preserve()
                cr.set_source_rgba(0, 0, 0, 0.6)
                cr.set_line_width(1)
                cr.stroke()
        if it.get("grp"):                                          # Gruppe: Kettensymbol oben rechts
            cr.set_font_size(10)
            cr.set_source_rgba(1, 1, 1, 0.9)
            cr.move_to(xb - 14, y + 11)
            cr.show_text("∞")
        if it is not self.sel and (it["id"] in self.picked or (self.sel and it.get("grp") and it.get("grp") == self.sel.get("grp"))):
            cr.set_source_rgba(*acc, 0.8)                           # mitmarkiert / gleiche Gruppe
            cr.set_line_width(1.5)
            cr.set_dash([5.0, 3.0])
            cr.rectangle(xa + 1, y + 1, wpx - 2, lh - 2)
            cr.stroke()
            cr.set_dash([])
        if it is self.sel:
            cr.set_source_rgba(*acc, 1)
            cr.set_line_width(2.5)
            cr.rectangle(xa + 1.25, y + 1.25, wpx - 2.5, lh - 2.5)
            cr.stroke()
            cr.rectangle(xa, y, 3, lh)                              # Greifkanten
            cr.rectangle(xb - 3, y, 3, lh)
            cr.fill()

    # ----- Maus
    def hit_edge(self, it, x):
        xa, xb = self.x_of(it["pos"]), self.x_of(it["pos"] + self.length(it))
        if abs(x - xa) <= EDGE:
            return "l"
        if abs(x - xb) <= EDGE:
            return "r"
        return None

    def item_hit(self, x, y):
        if y - self._vy() < RULER or y >= self.lane_y(self.lane_count()):
            return None
        t = self.t_of(x)
        lane = self.lane_at(y)
        for it in self.items:
            if lane in (it["lane"], self.alane(it)) and not self.locked(it) and it["pos"] - EDGE / max(1e-6, self._px_s()) <= t <= it["pos"] + self.length(it) + EDGE / max(1e-6, self._px_s()):
                return it
        return None

    def _px_s(self):
        return (self._tl_w() - 16) / self.span

    def snap_targets(self, skip):
        pts = [0.0, self.playhead] + [m["t"] for m in self.markers] + self.beat_times()
        for o in self.items:
            if o is skip:
                continue
            pts.append(o["pos"])
            pts.append(o["pos"] + self.length(o))
        return pts

    def snap(self, t, skip, also_end=0.0):
        """t (und t+also_end, z. B. das Ende eines Stücks) an nahe Kanten einrasten; liefert (t', Führungslinie-x)."""
        if not self.magnet:
            return t, None
        lim = SNAP_PX / max(1e-6, self._px_s())
        best, guide = None, None
        for p in self.snap_targets(skip):
            for cand, edge in ((t, p), (t + also_end, p)):
                d = abs(cand - p)
                if d < lim and (best is None or d < best[0]):
                    best, guide = (d, p - (cand - t)), p
        if best:
            return best[1], self.x_of(guide)
        return t, None

    def on_motion(self, ctrl, x, y):
        self._hover_x = x
        old = (self._hover_snap, self._hover_edge)
        self._hover_snap = self._hover_edge = None
        it = self.item_hit(x, y)
        if self.tool == "cut":
            if it and self.magnet:
                self._hover_snap = self.snap(self.t_of(x), it)[1]
            self.timeline.set_cursor_from_name("crosshair" if it else "default")
        else:
            edge = self.hit_edge(it, x) if it else None
            mark = self.marker_at(x, y)
            if edge and not self._drag:
                self._hover_edge = (it["id"], edge, self.lane_at(y))
            if it is None and not mark and not self._drag:
                self._hover_snap = self.snap_mouse(self.t_of(x))[1]
            self.timeline.set_cursor_from_name("col-resize" if edge else "grab" if it or mark else "default")
        if self.tool == "cut" or old != (self._hover_snap, self._hover_edge):
            self.timeline.queue_draw()

    def on_drag_begin(self, g, x, y):
        self.timeline.grab_focus()
        if not self.sources:
            return
        self._hover_edge = self._hover_snap = None
        m = self.marker_at(x, y)
        if m:                                           # Marker: anklicken markiert, ziehen verschiebt, Entf löscht
            self.stop()
            self._drag = {"mode": "marker", "id": m["id"], "undo": self._state(), "moved": False}
            self.select_marker(m)
            return
        self.mark_sel = None
        if y - self._vy() < RULER:                      # Lineal: Abspielkopf setzen/ziehen (magnetisch)
            self._drag = {"mode": "seek"}
            self.stop()
            t, self._snap_x = self.snap_mouse(self.t_of(x))
            self.seek(t)
            return
        it = self.item_hit(x, y)
        if self.tool == "cut":
            if it:
                T = self.t_of(x)
                if self.magnet:
                    T, _g = self.snap(T, it)
                self.stop()
                self.save_undo("Teilen")
                new = self.split_item(it, T)
                if new:
                    self.sel = new
                    self.mark_dirty()
                    self.refresh_list()
                else:
                    self.undo_stack.pop()
                    self.refresh_history()
                    self.tab.notify("Nicht direkt an einer Kante schneiden.")
            return
        if it is None:
            self.sel = None
            self.picked = set()
            self.stop()
            self._drag = {"mode": "seek"}
            t, self._snap_x = self.snap_mouse(self.t_of(x))
            self.seek(t)
            self.refresh_list()
            return
        if any(self.locked(o) for o in self.members(it)):
            self.tab.notify("Ein Stück der Gruppe liegt auf einer gesperrten Spur.")
            return
        if self._shift_click:                           # Umschalt+Klick: Mehrfachauswahl umschalten
            self._shift_click = False
            if self.sel is None:
                self.sel = it
            elif it is not self.sel:
                self.picked ^= {it["id"]}
            self.refresh_list()
            return
        if it is not self.sel and it["id"] not in self.picked:
            self.picked = set()
        self.sel = it
        edge = self.hit_edge(it, x)
        self._drag = {"mode": "trim" + edge if edge else "move", "it": it, "x0": x, "y0": y, "t0": self.t_of(x),
                      "orig": dict(it), "undo": self._state(), "moved": False, "extra": {},
                      "linked": self.alane(it) is not None and self.lane_at(y) == self.alane(it),
                      "group": {o["id"]: o["pos"] for o in self.members(it) if o is not it}}
        self.stop()
        self.timeline.set_cursor_from_name("col-resize" if edge else "grabbing")
        self.refresh_list()

    def on_drag_update(self, g, dx, dy):
        d = self._drag
        if not d:
            return
        ok, sx, sy = g.get_start_point()
        x, y = sx + dx, sy + dy
        d["vx"], d["vy"] = x - self.tl_scroll.get_hadjustment().get_value(), y - self._vy()
        if abs(dx) > 2 or abs(dy) > 2:
            d["pulled"] = True
            if not self._edge_id:
                self._edge_id = GLib.timeout_add(40, self._scroll_edge)
        self.drag_to(x, y)

    def drag_to(self, x, y):
        """Ziehen: Zeiger steht bei x, y (Zeitleisten-Koordinaten)."""
        d = self._drag
        if d["mode"] == "seek":
            t, self._snap_x = self.snap_mouse(self.t_of(x))
            return self.seek(t)
        if d["mode"] == "marker":
            m = self.cur_marker()
            if m and (d["moved"] or d.get("pulled")):
                d["moved"] = True
                m["t"], self._snap_x = self.snap_mouse(min(self.t_of(x), self.span), skip_marker=m["id"], playhead=True)
                self.timeline.queue_draw()
            return
        it, o = d["it"], d["orig"]
        if d.get("pulled"):
            d["moved"] = True
        if not d["moved"]:
            return
        dt = self.t_of(x) - d["t0"]
        self._snap_x = None
        if d["mode"] == "move":
            ln = self.length(it)
            pos, gx = self.snap(max(0.0, o["pos"] + dt), it, also_end=ln)
            self._snap_x = gx
            it["pos"] = max(0.0, pos)
            if d["group"]:                               # Gruppe/Mehrfachauswahl wandert mit
                dp = max(it["pos"] - o["pos"], -min([o["pos"]] + list(d["group"].values())))
                it["pos"] = o["pos"] + dp
                for x_ in self.items:
                    if x_["id"] in d["group"]:
                        x_["pos"] = d["group"][x_["id"]] + dp
            self.drag_lanes(d, it, y)
        elif d["mode"] == "trimr":
            e = o["e"] + dt
            end_t, gx = self.snap(it["pos"] + (e - it["s"]), it)
            e = it["s"] + (end_t - it["pos"])
            it["e"] = max(it["s"] + MIN_LEN, min(e, self.sources[it["src"]]["dur"]))
            self._snap_x = gx
        else:                                            # trimml: linke Kante, rechte bleibt stehen
            right = o["pos"] + (o["e"] - o["s"])
            pos, gx = self.snap(o["pos"] + dt, it)
            pos = min(pos, right - MIN_LEN)
            s = o["s"] + (pos - o["pos"])
            if s < 0:
                pos, s = pos - s, 0.0
            it["pos"], it["s"] = max(0.0, pos), max(0.0, s)
            self._snap_x = gx
        self.timeline.queue_draw()

    def drag_lanes(self, d, it, y):
        """Beim Ziehen: Spur unter dem Zeiger; über den Rand von Bild bzw. Ton hinaus taucht eine neue auf."""
        linked = d.get("linked")                         # am verknüpften Ton gegriffen: nur er wechselt die Spur
        lo, hi = self.zone(self.has_v(it) and not linked)
        step = self.lane_h() + GAP
        want = int((y - RULER) // step)
        if y < self.lane_y(lo) - NEW_LANE_PX:
            want = min(want, lo - 1)
        elif y < self.lane_y(hi) + NEW_LANE_PX:          # erst ein Stück hinter dem Rand
            want = max(lo, min(hi - 1, want))
        group = [it] + [o for o in self.items if o["id"] in d["group"]]
        want = max(lo - 1, min(hi, want))
        if linked:
            made = want >= hi and not d["extra"].get("bot") and self.insert_lane(hi, False)
            if made:
                d["extra"]["bot"] = True
            it["alane"] = max(lo, min(hi if made else hi - 1, want))
        else:
            made = self.shift_lanes(it, group, want - it["lane"], d["extra"])
        if made:
            self.resize_timeline()
        va, top = self.tl_scroll.get_vadjustment(), self.lane_y(it["alane" if linked else "lane"])
        if top - RULER < va.get_value():                 # Spur im Blick behalten
            va.set_value(top - RULER)
        elif top + self.lane_h() > va.get_value() + va.get_page_size():
            va.set_value(top + self.lane_h() - va.get_page_size())

    def on_drag_end(self, g, dx, dy):
        d, self._drag = self._drag, None
        self._snap_x = None
        if not d or d["mode"] == "seek":
            self.timeline.queue_draw()
            return
        if d["mode"] == "marker":
            m = self.cur_marker()
            if d["moved"]:
                self.push_undo("Marker verschieben", d["undo"])
                self._markers_changed()
            elif m:
                self.seek(m["t"])
            return
        it = d["it"]
        if not d["moved"]:
            self.timeline.queue_draw()
            self.seek(self.playhead)
            if d["mode"] in ("trimr", "triml"):          # Kante nur angeklickt: Übergänge/Blenden dafür zeigen
                self.edge_popover(it["id"], "r" if d["mode"] == "trimr" else "l")
            return
        if d["mode"] == "move" and any(self.lane_locked(o["alane"] if o is it and d["linked"] else o["lane"])
                                       for o in self.items if o is it or o["id"] in d["group"]):
            self._restore(d["undo"])
            self.tab.notify("Diese Spur ist gesperrt.")
            return self.after_edit()
        if d["group"] and d["mode"] == "move":
            ids = set(d["group"]) | {it["id"]}
            if any(self._clashes(o, ids) for o in self.items if o["id"] in ids):
                self._restore(d["undo"])
                self.tab.notify("Die Gruppe passt dort nicht hin – da liegen schon Stücke.")
                return self.after_edit()
        else:
            it["pos"] = self.free_pos(it)                    # nie zwei Stücke auf derselben Spur übereinander
        lo, hi = self.zone(self.has_v(it) and not d["linked"])
        if d["extra"].get("bot"):                            # aufgetauchte, dann doch nicht benutzte Spuren verschwinden
            self.drop_lane(hi - 1)
        if d["extra"].get("top"):
            self.drop_lane(lo)
        self.push_undo("Verschieben" if d["mode"] == "move" else "Kürzen", d["undo"])
        self.mark_dirty()
        self.after_edit()

    def after_edit(self):
        self.afterload_light()
        self.refresh_list()

    def afterload_light(self):
        self.recalc()
        self.subtitle = f"{fmt(self.dur, False)}" + (f" · {len(self.sources)} Clips" if len(self.sources) > 1 else "")
        self.tab.set_title(self.title, self.subtitle)
        self.resize_timeline()
        self.update_time()
        self.seek(self.playhead)

    def free_pos(self, it):
        """Nächste freie Stelle für it auf seiner Spur (ohne Überlappung)."""
        ln = self.length(it)
        others = sorted((o for o in self.items if o is not it and it["lane"] in (o["lane"], self.alane(o))), key=lambda o: o["pos"])
        pos = it["pos"]

        def clash(p):
            return any(p < o["pos"] + self.length(o) - 1e-6 and p + ln > o["pos"] + 1e-6 for o in others)
        if not clash(pos):
            return pos
        cands = [0.0] + [o["pos"] + self.length(o) for o in others] + [max(0.0, o["pos"] - ln) for o in others]
        ok = [c for c in cands if c >= 0 and not clash(c)]
        return min(ok, key=lambda c: abs(c - pos)) if ok else pos

    # ----- Tasten, Rad
    def on_scroll(self, ctrl, dx, dy):
        """Strg/Alt+Rad = zoomen am Zeiger, Strg+Umschalt+Rad = Spurhöhe, zwei Finger = verschieben, Rad = seitwärts, Umschalt+Rad = Spuren hoch/runter."""
        st = ctrl.get_current_event_state()
        ha, va = self.tl_scroll.get_hadjustment(), self.tl_scroll.get_vadjustment()
        touch = ctrl.get_unit() == Gdk.ScrollUnit.SURFACE    # Touchpad: dx/dy sind Pixel
        if st & Gdk.ModifierType.CONTROL_MASK and st & Gdk.ModifierType.SHIFT_MASK:
            self.lane_scale.set_value(self.lane_k * 100 * math.exp(-0.17 * (dy or dx) / (20 if touch else 1)))
            return True
        if st & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            hx = self._hover_x if self._hover_x is not None else ha.get_value() + self._view_w() / 2
            self.set_zoom(self.zoom * math.exp(-0.17 * (dy or dx) / (20 if touch else 1)), hx - ha.get_value())
            return True
        if touch:                                          # zwei Finger: frei in beide Richtungen
            self.scroll_to(ha.get_value() + dx, va.get_value() + dy)
            return True
        if st & Gdk.ModifierType.SHIFT_MASK:
            self.scroll_to(ha.get_value(), va.get_value() + (dy or dx) * 30)
            return True
        if dx == 0 and self.zoom <= 1.0001:
            if va.get_upper() - va.get_page_size() < 1:
                return False                               # nichts zu scrollen: Seite darf scrollen
            self.scroll_to(ha.get_value(), va.get_value() + dy * 30)
            return True
        d = (dx + dy) if abs(dx) < 1e-9 or abs(dy) < 1e-9 else dx
        self.scroll_to(ha.get_value() + d * ha.get_page_size() * 0.12, va.get_value())
        return True

    def on_key(self, ctrl, keyval, code, mods):
        k = Gdk.keyval_name(keyval) or ""
        shift = bool(mods & Gdk.ModifierType.SHIFT_MASK)
        c = bool(mods & Gdk.ModifierType.CONTROL_MASK)
        focus = self.get_root().get_focus()
        if isinstance(focus, (Gtk.Text, Gtk.TextView, Gtk.Editable, Gtk.DropDown, Gtk.SpinButton, Gtk.Scale)):
            return False
        alt = bool(mods & Gdk.ModifierType.ALT_MASK)
        kl = k.lower()
        if kl == "k":
            self._k_down = True
        if k == "space":
            self.toggle_play()
        elif not c and not alt and kl in ("j", "l"):
            d = -1 if kl == "j" else 1
            if self._k_down:                               # K gehalten: Bild für Bild
                self.stop()
                self.seek(self.playhead + d / self.fps)
            else:
                self.shuttle_key(d)
        elif not c and not alt and kl == "k":
            self.stop()
        elif c and not alt and k in ("Left", "Right"):
            self.jump_kf(-1 if k == "Left" else 1)
        elif alt and k in ("Left", "Right") and self.cur_marker():
            self.move_marker(self.cur_marker(), self.cur_marker()["t"] + (-1 if k == "Left" else 1) * (1.0 if shift else 1 / self.fps))
        elif alt and k in ("Left", "Right"):
            self.nudge_sel((-1 if k == "Left" else 1) * (1.0 if shift else 1 / self.fps))
        elif alt and k in ("Up", "Down"):
            self.move_lane(-1 if k == "Up" else 1)
        elif not c and k in ("comma", "period", "semicolon", "colon", "less", "greater"):
            d = -1 if k in ("comma", "semicolon", "less") else 1
            self.trim_frame(end=shift or k in ("semicolon", "colon"), d=d)
        elif not c and kl == "n":
            self.magnet_btn.set_active(not self.magnet_btn.get_active())
            self.tab.notify("Magnetisch " + ("an" if self.magnet else "aus"))
        elif not c and kl == "g":
            self.grid_btn.set_active(not self.grid_btn.get_active())
        elif c and kl == "l":
            self.loop_btn.set_active(not self.loop_btn.get_active())
            self.tab.notify("Schleife " + ("an" if self.loop else "aus"))
        elif c and kl == "s":
            self.save_project_as() if shift else self.save_project()
        elif c and kl == "o":
            self.pick_project()
        elif c and not shift and kl == "x":
            self.cut_sel()
        elif c and k in ("plus", "equal", "KP_Add"):
            self.set_ui_scale(self.ui_k + 0.05)
        elif c and k in ("minus", "KP_Subtract"):
            self.set_ui_scale(self.ui_k - 0.05)
        elif c and k in ("0", "KP_0"):
            self.set_ui_scale(1.0)
        elif not c and not alt and kl == "w":
            self.set_tall(not self.tall)
        elif c and kl == "i":
            self.pick_add()
        elif c and shift and kl == "e":
            self.insp_btns["export"].set_active(True)
            self.export()
        elif not c and not alt and k in ("1", "2", "3", "4", "5", "6", "7"):
            self.insp_btns[("media", "edit", "clip", "ton", "look", "format", "export")[int(k) - 1]].set_active(True)
        elif k in ("question", "F1"):
            self.keys_btn.popup()
        elif k in ("Left", "Right"):
            d = -1 if k == "Left" else 1
            self.stop()
            self.seek(self.playhead + (d if shift else d / self.fps))
        elif k == "Home":
            self.seek(0)
        elif k == "End":
            self.seek(self.dur)
        elif c and k.lower() == "z" and not shift:
            self.undo()
        elif (c and k.lower() == "y") or (c and shift and k.lower() == "z"):
            self.redo()
        elif c and k.lower() == "c":
            self.copy_sel()
        elif c and k.lower() == "v":
            self.paste()
        elif c and k.lower() == "d":
            self.duplicate()
        elif k in ("Up", "Down"):
            self.jump_edit(-1 if k == "Up" else 1)
        elif k in ("plus", "equal", "KP_Add"):
            self.set_zoom(self.zoom * 1.4)
        elif k in ("minus", "KP_Subtract"):
            self.set_zoom(self.zoom / 1.4)
        elif shift and not c and k.lower() == "z":
            self.zoom_fit()
        elif shift and not c and kl == "f":
            self.toggle_fullscreen()
        elif not c and k.lower() == "f":
            self.zoom_sel()
        elif not c and k.lower() == "s":
            self.split(announce=True)
        elif not c and not shift and k.lower() == "v":
            self.tool_btns["drag"].set_active(True)
        elif not c and k.lower() == "c":
            self.tool_btns["cut"].set_active(True)
        elif k in ("Delete", "BackSpace") and self.cur_marker():
            self.delete_marker(self.cur_marker())
        elif k in ("Delete", "BackSpace"):
            self.delete_sel(ripple=shift)
        elif not c and kl == "b":
            self.toggle_marker()
        elif not c and not shift and kl == "t":
            self.trans_nearest()
        elif not c and shift and kl == "t":
            self.add_text()
        elif c and kl == "g":
            self.ungroup_sel() if shift else self.group_sel()
        elif not c and k.lower() == "m":
            if self.sel:
                self._set_clip("mute", not self.sel.get("mute", False))
                self._sync_clip_ui()
        elif not c and k.lower() == "i":
            self.trim_start()
        elif not c and k.lower() == "o":
            self.trim_end()
        else:
            return False
        return True

    # ----- J/K/L
    def shuttle_key(self, d):
        """L/J: abspielen bzw. rückwärts; nochmal in dieselbe Richtung = schneller, Gegenrichtung = wieder 1×."""
        cur = self.shuttle or (1 if self.playing else 0)
        if cur and (cur > 0) == (d > 0):
            nxt = d * SHUTTLE[min(len(SHUTTLE) - 1, SHUTTLE.index(abs(cur)) + 1)]
        else:
            nxt = d
        self.set_shuttle(nxt)

    def set_shuttle(self, v):
        self.stop()
        if v == 0:
            return
        if v == 1:
            self.toggle_play()
            self.shuttle = 1
            return
        # schneller/rückwärts kann der Player nicht: Bilder ansteuern (ohne Ton)
        self.shuttle = v
        self._T0, self._t0, self._sh_last = self.playhead, time.monotonic(), 0.0
        self.play_btn.set_label(I["pause"])
        self._sh_id = self.timeline.add_tick_callback(self._shuttle_tick)
        self.tab.notify(("◀◀ " if v < 0 else "▶▶ ") + f"{abs(v)}×")

    def _shuttle_tick(self, widget, clock):
        now = time.monotonic()
        if now - self._sh_last < 1 / 15:                 # Suchen kostet: 15 Bilder/s reichen zum Spulen
            return GLib.SOURCE_CONTINUE
        self._sh_last = now
        T = self._T0 + self.shuttle * (now - self._t0)
        if T <= 0 or T >= self.dur:
            self.stop()
            self.seek(T)
            return GLib.SOURCE_REMOVE if self._sh_id is None else GLib.SOURCE_CONTINUE
        self.seek(T)
        self.keep_playhead_visible()
        return GLib.SOURCE_CONTINUE

    # ----- Stück per Tastatur
    def _key_edit(self):
        if not self.sel:
            self.tab.notify("Erst ein Stück anklicken.")
            return None
        if any(self.locked(o) for o in self.members(self.sel)):
            self.tab.notify("Ein Stück der Gruppe liegt auf einer gesperrten Spur.")
            return None
        self.stop()
        return self.sel

    def _clashes(self, it, ignore=()):
        ln = self.length(it)
        return any(o is not it and o["id"] not in ignore and it["lane"] in (o["lane"], self.alane(o))
                   and it["pos"] < o["pos"] + self.length(o) - 1e-6 and it["pos"] + ln > o["pos"] + 1e-6 for o in self.items)

    def _key_done(self, it, undo, label="Bearbeiten", group=None):
        group = group or [it]
        ids = {o["id"] for o in group}
        if any(self._clashes(o, ids) for o in group):   # würde ein anderes Stück überdecken → zurück
            sid = it["id"]
            self._restore(self._key_undo)
            self.sel = next((i for i in self.items if i["id"] == sid), None)
            self.after_edit()
            return self.tab.notify("Da liegt schon ein Stück.")
        self.push_undo(label, self._key_undo)
        self.mark_dirty()
        self.after_edit()

    def _key_begin(self):
        it = self._key_edit()
        if it:
            self._key_undo = self._state()
        return it, dict(it) if it else None

    def nudge_sel(self, dt):
        it, undo = self._key_begin()
        if it:
            g = self.members(it)
            dt = max(dt, -min(o["pos"] for o in g))
            for o in g:
                o["pos"] += dt
            self._key_done(it, undo, "Verschieben", g)

    def move_lane(self, d):
        it, undo = self._key_begin()
        if it:
            g = self.members(it)
            self.shift_lanes(it, g, d)
            self._key_done(it, undo, "Spur wechseln", g)

    def trim_frame(self, end, d):
        """Anfang bzw. Ende des Stücks um ein Bild verschieben (Anfang: das Ende bleibt stehen)."""
        it, undo = self._key_begin()
        if not it:
            return
        f = d / self.fps
        if end:
            it["e"] = max(it["s"] + MIN_LEN, min(it["e"] + f, self.sources[it["src"]]["dur"]))
        else:
            s = max(0.0, min(it["s"] + f, it["e"] - MIN_LEN))
            it["pos"] = max(0.0, it["pos"] + (s - it["s"]))
            it["s"] = s
        self._key_done(it, undo, "Kürzen")

    # ----- Raster in der Vorschau, Tastenübersicht
    def draw_grid(self, area, cr, w, h):
        cr.set_source_rgba(1, 1, 1, 0.45)
        cr.set_line_width(1)
        for f in (1 / 3, 2 / 3):
            cr.move_to(round(w * f) + 0.5, 0); cr.line_to(round(w * f) + 0.5, h)
            cr.move_to(0, round(h * f) + 0.5); cr.line_to(w, round(h * f) + 0.5)
        cr.stroke()
        if self.proj.get("preset") in ("reel", "story", "tiktok", "shorts"):
            # Hier liegen bei Instagram/TikTok Name, Text und Knöpfe: nichts Wichtiges hinlegen
            cr.set_source_rgba(1, 0.3, 0.3, 0.22)
            cr.rectangle(0, 0, w, h * 0.13); cr.fill()
            cr.rectangle(0, h * 0.78, w, h * 0.22); cr.fill()
            cr.rectangle(w * 0.86, h * 0.45, w * 0.14, h * 0.33); cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.8)
            cr.set_font_size(max(9, h / 70))
            cr.move_to(8, h * 0.13 - 6); cr.show_text("verdeckt von der App")
            cr.move_to(8, h * 0.78 + max(9, h / 70) + 4); cr.show_text("verdeckt: Name, Text, Ton")
        cr.set_source_rgba(1, 1, 1, 0.7)                 # kleines Kreuz in der Mitte
        cr.move_to(w / 2 - 8, h / 2); cr.line_to(w / 2 + 8, h / 2)
        cr.move_to(w / 2, h / 2 - 8); cr.line_to(w / 2, h / 2 + 8)
        cr.stroke()

    def keys_popover(self):
        pop = Gtk.Popover()
        cols = Gtk.Box(spacing=24, margin_start=10, margin_end=10, margin_top=6, margin_bottom=8)
        for part in ((KEYS[0], KEYS[1], KEYS[3]), (KEYS[2],)):
            g = Gtk.Grid(column_spacing=10, row_spacing=3)
            r = 0
            for head, rows in part:
                t = Gtk.Label(label=head, xalign=0)
                t.add_css_class("keys-title")
                g.attach(t, 0, r, 2, 1)
                r += 1
                for key, what in rows:
                    k = Gtk.Label(label=key, xalign=0)
                    k.add_css_class("key-cap")
                    g.attach(k, 0, r, 1, 1)
                    g.attach(Gtk.Label(label=what, xalign=0), 1, r, 1, 1)
                    r += 1
            cols.append(g)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                propagate_natural_width=True, max_content_height=520)   # passt auch auf kleine Bildschirme
        sc.set_child(cols)
        pop.set_child(sc)
        return pop

    # ----- Zeitleistenhöhe (Griff über der Zeitleiste)
    def _resize_begin(self, *_):
        self._tl0 = self.tl_h
        self._resizing = True
        self._saved_pic = self.picture.get_paintable()
        self.picture.set_paintable(None)          # Video während des Ziehens ausblenden: das Ruckeln kam vom Neuberechnen
        self.picture.set_layers([])

    def _resize_to(self, h, now=False):
        self._tl_pending = int(max(100, min(520, h)))
        if now:
            self._apply_resize()
            return
        if not getattr(self, "_resize_tick", None):
            self._resize_tick = self.add_tick_callback(self._resize_frame)

    def _resize_frame(self, widget, clock):
        self._apply_resize()
        self._resize_tick = None
        return GLib.SOURCE_REMOVE

    def _apply_resize(self):
        if self._tl_pending is None or self._tl_pending == self.tl_h:
            return
        self.tl_h = self._tl_pending
        self.tl_scroll.set_size_request(-1, self.tl_h)
        self.timeline.set_content_height(max(self.tl_h - 14, self.content_h()))
        self.timeline.queue_draw()
        self.heads.queue_draw()

    def _resize_end(self, *_):
        self._apply_resize()
        self._resizing = False
        self.cur_src = None
        self.sync_players(self.playhead, force=True)         # Bild wieder einsetzen
        try:
            import settings_menu
            settings_menu.put("timeline_h", self.tl_h)
        except Exception:
            pass

    # ================= Export =================
    def export(self):
        if not self.items:
            return
        fmt_i = self.fmt_i if self.has_video else 3
        ext = [".mp4", ".webm", ".gif", ".mp3"][fmt_i]
        stem = os.path.splitext(os.path.basename(self.path))[0]
        folder = os.path.expanduser("~/Videos")
        os.makedirs(folder, exist_ok=True)
        dlg = Gtk.FileDialog(title="Schnitt exportieren", initial_name=f"{stem}-schnitt{ext}",
                             initial_folder=Gio.File.new_for_path(folder))

        def done(d, res):
            try:
                out = d.save_finish(res).get_path()
            except GLib.Error:
                return
            if not out.lower().endswith(ext):
                out += ext
            self.run_export(out, fmt_i)
        dlg.save(self.tab.win, None, done)

    def build_cmd(self, out, fmt_i, hw=False, kbit=None):
        """ffmpeg-Argumente: Bild = oberste Spur zuoberst über Schwarz, Ton = alle Stücke gemischt."""
        items = sorted(self.items, key=lambda i: (-i["lane"], i["pos"]))      # unterste Spur zuerst zeichnen
        total = max(self.dur, 0.1)
        if not self.has_video:
            fmt_i = 3
        audio = self.has_audio and self.keep_audio() and fmt_i != 2
        W, H = self.out_size()
        fps = self.out_fps()
        hdr = self.proj["hdr"] and fmt_i == 0               # HDR nur als MP4 (H.265, HLG)
        pf = "yuv420p10le" if hdr else "yuv420p"
        fit = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" if self.proj["fill"] else
               f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2")
        tags = ("color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc" if hdr else
                "color_primaries=bt709:color_trc=bt709:colorspace=bt709")
        parts = []
        if fmt_i != 3:
            parts.append(f"color=c=black:s={W}x{H}:r={fps:.3f}:d={total:.3f},format={pf}[base0]")
            n = 0
            links = self.links()
            for it in items:
                c = self.sources[it["src"]]
                if not self.shown(it):
                    continue
                ln = self.length(it)
                conv = ("," + TONEMAP) if c.get("hdr") and not hdr else ("," + TO_HLG) if hdr and not c.get("hdr") else ""
                if hdr and c.get("alpha") and not c.get("hdr"):   # zscale zerstört Durchsichtiges → Alpha getrennt führen
                    conv = (f",format=yuva444p10le,split[ac{n}][aa{n}];[aa{n}]alphaextract[al{n}];"
                            f"[ac{n}]format=yuv444p10le,{TO_HLG}[ah{n}];[ah{n}][al{n}]alphamerge")
                if it.get("cc"):                          # Farbe angleichen: wie in der Vorschau (vor der Umrechnung)
                    g_, o_ = it["cc"]["g"], it["cc"]["o"]
                    conv = (f",format=rgba64le,colorchannelmixer=rr={g_[0]}:gg={g_[1]}:bb={g_[2]}:"
                            f"ra={o_[0]}:ga={o_[1]}:ba={o_[2]}" + conv)
                trim = (f"[{it['src']}:v]trim=start={it['s']:.3f}:end={it['e']:.3f},"
                        f"setpts=PTS-STARTPTS+{it['pos']:.3f}/TB,")
                if self.proj.get("interp") and not c.get("img") and (c.get("fps") or fps) < fps - 0.5:
                    trim += f"minterpolate=fps={fps:.3f}:{MCI},"      # flüssig statt Bilder wiederholen
                ox = oy = "0"
                full = self.full_frame(it)
                fxs = item_fx(it, links, self.length, full)
                lk = links.get(it["id"], {})
                din = lk["in"][1] if lk.get("in") else 0.0
                dout = lk["out"][1] if lk.get("out") else 0.0
                t_on, t_off = it["pos"] - din / 2, it["pos"] + ln + dout / 2
                apf = ("yuva420p10le" if hdr else "yuva420p") if any("a" in f[2] or "w" in f[2] for f in fxs) else pf
                if not full or c.get("img"):              # Ebene: verschoben, skaliert, gedreht, durchsichtig
                    chain, ox, oy = layer_filter(c, it, W, H, self.proj["fill"], conv, hdr)
                    chain = f"{trim}{chain},fps={fps:.3f}"
                elif din or dout:                         # Übergang: Stück vorn/hinten verlängern (sonst Bild halten)
                    a_ = it["s"] - din / 2
                    b_ = it["e"] + dout / 2
                    pre, post = max(0.0, -a_), max(0.0, b_ - (c["dur"] or b_))
                    pad = (f",tpad=start_duration={pre:.4f}:start_mode=clone" if pre > 1e-3 else "") + \
                          (f",tpad=stop_duration={post:.4f}:stop_mode=clone" if post > 1e-3 else "")
                    interp = trim.split(",setpts=PTS-STARTPTS+")[1].split(",", 1)[1] if "minterpolate" in trim else ""
                    chain = (f"[{it['src']}:v]trim=start={max(0.0, a_):.4f}:end={min(b_, c['dur'] or b_):.4f},"
                             f"setpts=PTS-STARTPTS,{interp}{fit}{conv},setsar=1,fps={fps:.3f},format={apf}{pad},"
                             f"setpts=PTS+{t_on:.4f}/TB")
                else:
                    chain = f"{trim}{fit}{conv},setsar=1,fps={fps:.3f},format={apf}"
                chain += self.fx_chain(fxs, n, W, H, fps, full, c.get("span") or (0.0, 1.0))
                if full and any("x" in f[2] for f in fxs):
                    ox = f"'({fx_ffmpeg(fxs, 'x', 0)})*{W}'"
                elif not full:                            # Ebene/Text: Animations-Versatz zur Lage dazu
                    if any("x" in f[2] for f in fxs):
                        ox = f"'{ox.strip(chr(39))}+({fx_ffmpeg(fxs, 'x', 0)})*{W}'"
                    if any("y" in f[2] for f in fxs):
                        oy = f"'{oy.strip(chr(39))}+({fx_ffmpeg(fxs, 'y', 0)})*{H}'"
                parts.append(f"{chain}[v{n}]")
                parts.append(f"[base{n}][v{n}]overlay=x={ox}:y={oy}:eval=frame:eof_action=pass:format={'yuv420p10' if hdr else 'yuv420'}:"
                             f"enable='between(t,{t_on:.3f},{t_off:.3f})'[base{n + 1}]")
                n += 1
                for k, (t0, d, form, rev, _ro) in enumerate(f for f in fxs if "c" in f[2]):   # Schwarz-/Weißblende
                    a_expr = fx_ffmpeg([(t0, d, {"c": form["c"]}, rev, _ro)], "c", 0, var="T")
                    parts.append(f"color=c={form['c'][0]}@0:s={W}x{H}:r={fps:.3f}:d={total:.3f},format=yuva420p,"
                                 f"geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*clip({a_expr},0,1)':"
                                 f"enable='between(t,{t0:.4f},{t0 + d:.4f})'[c{n}]")
                    parts.append(f"[base{n}][c{n}]overlay=eof_action=pass:format={'yuv420p10' if hdr else 'yuv420'}:"
                                 f"enable='between(t,{t0:.4f},{t0 + d:.4f})'[base{n + 1}]")
                    n += 1
            for it in items:                              # Unkenntlich machen (auf dem zusammengesetzten Bild)
                for m in it.get("masks") or []:
                    parts += mask_filter(m, it, W, H, fps, n, f"[base{n}]", f"[base{n + 1}]")
                    n += 1
            parts += grade.ffmpeg_graph(self.grade, W, H, fps, f"[base{n}]", "[graded]", f"format={pf},setparams={tags}")
            vlabel = "[graded]"
            subs = getattr(self, "subs", None) or {}
            if subs.get("on") and subs.get("cues"):
                parts.append(f"[graded]ass=filename='{subs_ass(subs, W, H)}'[subbed]")
                vlabel = "[subbed]"
        labels = []
        if audio or fmt_i == 3:
            alinks, xlinks = self.links(), self.alinks()
            for k, it in enumerate(items):
                c = self.sources[it["src"]]
                if not self.heard(it):
                    continue
                vol = f",volume={it['vol']:.3f}" if abs(it.get("vol", 1.0) - 1.0) > 0.005 else ""
                pre, post, wins = audio_fx(it, alinks, xlinks, self.length(it))
                a_ = max(0.0, it["s"] - pre)                  # im Übergang läuft der Ton weiter und blendet über
                b_ = min(c["dur"] or it["e"], it["e"] + post)
                ms = int(round((it["pos"] - (it["s"] - a_)) * 1000))
                fades = ""
                for t0, d, _f, _r, role in wins:
                    st = t0 - it["pos"] + it["s"] - a_        # Zeit im Ausschnitt
                    if role in ("in", "fin"):
                        fades += f",afade=t=in:st={max(0.0, st):.4f}:d={st + d - max(0.0, st):.4f}:curve=qsin"
                    else:
                        fades += f",afade=t=out:st={st:.4f}:d={min(d, b_ - a_ - st):.4f}:curve=qsin"
                clean = ",".join(x for x in (WIND if it.get("wind") else "", NR.get(it.get("nr", 0), "")) if x)
                lev = f",volume={level_gain(c):.2f}dB" if self.proj.get("level") and level_gain(c) else ""
                parts.append(f"[{it['src']}:a]atrim=start={a_:.3f}:end={b_:.3f},asetpts=PTS-STARTPTS,"
                             f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
                             f"{',' + clean if clean else ''}{lev}{vol}{fades},"
                             f"adelay={max(0, ms)}|{max(0, ms)}[a{k}]")
                labels.append((f"[a{k}]", c["has_video"]))
            if labels:
                ratio = DUCK.get(self.proj.get("duck", 0), DUCK[0])[1]
                speech = [l for l, v in labels if v]
                music = [l for l, v in labels if not v]

                def mix(ls, out):
                    if len(ls) == 1:
                        parts.append(f"{ls[0]}anull{out}")
                    else:
                        parts.append("".join(ls) + f"amix=inputs={len(ls)}:duration=longest:dropout_transition=0:normalize=0{out}")
                if ratio and speech and music:           # Musik duckt sich unter Sprache/Ton der Videos
                    mix(speech, "[sp]")
                    mix(music, "[mu]")
                    parts.append("[sp]asplit=2[sp1][spk]")
                    parts.append(f"[mu][spk]sidechaincompress=threshold=0.03:ratio={ratio}:attack=20:release=450:makeup=1[mud]")
                    parts.append("[sp1][mud]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[mx]")
                else:
                    mix([l for l, _v in labels], "[mx]")
                target = LOUD.get(self.proj.get("loud", "off"), LOUD["off"])[1]
                parts.append("[mx]" + (f"loudnorm=I={target}:TP=-1.5:LRA=11,aresample=48000" if target else "anull") + "[ao]")
                labels = [l for l, _v in labels]
        if fmt_i == 3:
            if not labels:
                raise RuntimeError("Kein Ton in diesem Schnitt.")
            return ["-filter_complex", ";".join(parts), "-map", "[ao]", "-t", f"{total:.3f}", "-c:a", "libmp3lame",
                    "-q:a", "2"], total
        if fmt_i == 2:
            parts.append(f"{vlabel}fps=15,scale='min(720,iw)':-2:flags=lanczos,split[g1][g2];[g1]palettegen=stats_mode=diff[p];"
                         f"[g2][p]paletteuse=dither=sierra2_4a[vo]")
            return ["-filter_complex", ";".join(parts), "-map", "[vo]", "-t", f"{total:.3f}", "-loop", "0"], total
        hw = hw and fmt_i == 0
        parts.append(f"{vlabel}split[vm][vr];[vm]format={'p010' if hdr else 'nv12'},hwupload[vo];"     # [ref]: siehe _encode
                     f"[vr]select='not(mod(n,{ref_step(total, fps)}))',{REF_VF}[ref]" if hw else f"{vlabel}null[vo]")
        args = (["-init_hw_device", f"vaapi=va:{VAAPI_DEV}", "-filter_hw_device", "va"] if hw else []) + \
               ["-filter_complex", ";".join(parts), "-map", "[vo]"]
        if audio and labels:
            args += ["-map", "[ao]"]
        args += ["-t", f"{total:.3f}"]
        gop = ["-g", str(int(round(fps * 2)))]               # alle 2 s ein Schlüsselbild: Plattformen spulen sauber
        if kbit:
            k = int(kbit)
            rate = ["-b:v", f"{k}k", "-maxrate", f"{int(k * 1.3)}k", "-bufsize", f"{2 * k}k"]
        if hdr:
            if hw:
                args += ["-c:v", "hevc_vaapi", "-profile:v", "main10"] + (rate + ["-rc_mode", "VBR"] if kbit else
                                                                          ["-rc_mode", "CQP", "-qp", "22"])
                args += ["-bsf:v", "extract_extradata"]   # AMD schreibt andere SPS/PPS als ffmpeg in hvcC setzt → hvc1 wäre Bildmüll
            else:
                args += ["-c:v", "libx265", "-preset", "medium", "-pix_fmt", pf, "-x265-params", "log-level=error"] + \
                        (rate if kbit else ["-crf", "20"])
            args += gop + ["-tag:v", "hvc1", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67",
                           "-colorspace", "bt2020nc", "-movflags", "+faststart"]
        elif fmt_i == 0:                                      # H.264 High, 4:2:0, AAC 48 kHz: nimmt jede Plattform
            if hw:
                args += ["-c:v", "h264_vaapi", "-profile:v", "high"] + (rate + ["-rc_mode", "VBR"] if kbit else
                                                                        ["-rc_mode", "CQP", "-qp", "20"])
            else:
                args += ["-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-pix_fmt", "yuv420p"] + \
                        (rate if kbit else ["-crf", "20"])
            args += gop + ["-movflags", "+faststart"]
        else:
            args += ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "4", "-row-mt", "1"] + \
                    (rate if kbit else ["-crf", "32", "-b:v", "0"])
            args += ["-c:a", "libopus", "-b:a", "128k"] if audio and labels else []
            return args, total
        if audio and labels:
            args += ["-c:a", "aac", "-b:a", "128k" if kbit else "192k", "-ar", "48000"]
        return args, total

    # ----- Grafikkarte, Zielgröße, Titelbild
    def hw_default(self):
        try:
            import settings_menu
            return os.path.exists(VAAPI_DEV) and settings_menu.get("cutter_vaapi", True) is not False
        except Exception:
            return os.path.exists(VAAPI_DEV)

    def _hw_toggled(self, btn):
        if hasattr(self, "hw_btn"):                          # nicht beim Aufbau
            import settings_menu
            settings_menu.put("cutter_vaapi", btn.get_active())
        self.apply_project()

    def use_hw(self):
        return hasattr(self, "hw_btn") and self.hw_btn.get_active() and self.hw_btn.get_sensitive() and self.fmt_i == 0

    def target_kbit(self):
        """Videobitrate (kbit/s) für die Zielgröße oder None. Ton: 128 kbit/s."""
        if not (self.target_btn.get_active() and self.fmt_i in (0, 1)):
            return None
        mb, dur = self.mb_spin.get_value(), max(self.dur, 0.1)
        a = 128 if self.has_audio and self.audio_btn.get_active() else 0
        return mb * 8000 * 0.96 / dur - a                # MB = 1 000 000 Byte, 4 % Puffer für den Container

    def size_card_sync(self):
        on = self.target_btn.get_active()
        self.size_row.set_visible(on)
        k = self.target_kbit() if on else None
        self.size_note.set_visible(on)
        if on and self.fmt_i not in (0, 1):
            self.size_note.set_label("Zielgröße gibt es nur für MP4 und WebM.")
        elif k is not None:
            self.size_note.set_label(f"≈ {k / 1000:.1f} Mbit/s fürs Bild bei {fmt(self.dur, False)} Länge" +
                                     (" – zu wenig, bitte mehr MB oder kürzer schneiden" if k < 150 else
                                      " – sichtbar unscharf" if k < 800 else ""))

    def set_cover(self, t=False):
        self.cover_t = self.playhead if t is False else t
        self.dirty = True
        self.sync_cover()

    def sync_cover(self):
        self.cover_lbl.set_label("Kein Titelbild. Abspielkopf auf ein schönes Bild stellen, dann „Dieses Bild“."
                                 if self.cover_t is None else
                                 f"Bild bei {fmt(self.cover_t)} – wird als JPG neben dem Video gespeichert "
                                 "(bei Instagram als Titelbild hochladen).")
        if hasattr(self, "timeline"):
            self.timeline.queue_draw()

    def fx_chain(self, fxs, n, W, H, fps, full, span=(0.0, 1.0)):
        """Filter für Übergänge/Blenden eines Stücks (nur in deren Zeitfenstern): Zoom, Unschärfe, Durchsichtigkeit."""
        out = ""
        if full and any("z" in f[2] for f in fxs):
            z = fx_ffmpeg(fxs, "z", 1)
            zmax = max(fx_value(f[2]["z"], k / 20) for f in fxs if "z" in f[2] for k in range(21))
            PW, PH = int(W * zmax / 2 + 2) * 2, int(H * zmax / 2 + 2) * 2
            # crop schneidet bei wechselnder Größe immer oben links aus → erst auf feste Größe auffüllen
            out += (f",scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2':eval=frame,"
                    f"pad=w={PW}:h={PH}:x='(ow-iw)/2':y='(oh-ih)/2':eval=frame,crop={W}:{H}")
        for key, name, size in (("b", f"gb{n}", H), ("bh", f"gh{n}", W)):
            win = [f for f in fxs if key in f[2]]
            if not win:
                continue
            # 4:2:0 – Farbebenen haben halbe Auflösung: dort halbes Sigma, sonst laufen die Farben doppelt so breit
            cmds = []
            for t0, d, form, rev, _ro in win:             # Stärke je Bild per sendcmd (gblur kann keine Zeit-Formel)
                steps = max(2, int(d * fps) + 1)
                for i in range(steps + 1):
                    pp = i / steps
                    v = max(0.0, fx_value(form[key], 1 - pp if rev else pp) * size)
                    cmds.append(f"{t0 + pp * d:.4f} gblur@{name}y sigma {v:.3f}")
                    cmds.append(f"{t0 + pp * d:.4f} gblur@{name}c sigma {v / 2:.3f}")
            en = fx_windows(fxs, (key,))
            hv = ":sigmaV=0" if key == "bh" else ""
            out += (f",sendcmd=c='{';'.join(cmds)}',gblur@{name}y=sigma=0:planes=9{hv}:enable='{en}',"
                    f"gblur@{name}c=sigma=0:planes=6{hv}:enable='{en}'")
        if any("a" in f[2] or "w" in f[2] for f in fxs):
            a = fx_ffmpeg(fxs, "a", 1, var="T")
            w = fx_ffmpeg(fxs, "w", 1, var="T")              # Aufdecken: Pixel links der Kante sichtbar
            out += (f",geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)*clip({a},0,1)"
                    f"*lt(X,W*({span[0]:.4f}+{span[1] - span[0]:.4f}*clip({w},0,1)))':"
                    f"enable='{fx_windows(fxs, ('a', 'w'))}'")
        return out

    def snapshot(self):
        """Eingefrorener Stand für den Export: Weiterschneiden ändert laufende Exporte nicht."""
        j = ExportSnap()
        j.items = [dict(i) for i in self.items]
        j.sources = [{k: c.get(k) for k in ("path", "has_video", "has_audio", "hdr", "w", "h", "fps", "dur", "bits",
                                            "img", "file", "ton", "span", "alpha", "vp9a")}
                     for c in self.sources]
        j.proj, j.grade = dict(self.proj), dict(self.grade)
        j.dur, j.fps, j.has_video, j.has_audio = self.dur, self.fps, self.has_video, self.has_audio
        j.tracks, j.flags = list(self.tracks), list(self.flags)
        j.audio = self.audio_btn.get_active()
        j.subs = json.loads(json.dumps(self.subs))
        return j

    def keep_audio(self):
        return self.audio_btn.get_active()

    def run_export(self, out, fmt_i):
        """Export in die Warteschlange stellen (läuft im Hintergrund, einer nach dem anderen)."""
        kbit = self.target_kbit()
        if kbit is not None and kbit < 150:
            return self.tab.notify("Zielgröße zu klein für diese Länge – mehr MB wählen oder kürzer schneiden.")
        if any(j.out == out and j.state in ("wait", "run") for j in EXPORTS.jobs):
            return self.tab.notify("Diese Datei steht schon in der Warteschlange.")
        snap = self.snapshot()
        try:
            snap.build_cmd(out, fmt_i, False, kbit)
        except RuntimeError as e:
            return self.tab.notify(str(e))
        job = ExportJob(snap, out, fmt_i, hw=self.use_hw() and fmt_i == 0 and kbit is None, kbit=kbit,
                        target=self.mb_spin.get_value() * 1e6 if kbit is not None else None,
                        cover_t=self.cover_t, title=self.title, notify=weakref.WeakMethod(self.tab.notify))
        busy = EXPORTS.busy()
        EXPORTS.add(job)
        self.insp_btns["export"].set_active(True)
        if busy:
            self.tab.notify(f"In der Warteschlange: {os.path.basename(out)}")

    def cancel_export(self):
        """Laufenden Export abbrechen."""
        for j in EXPORTS.jobs:
            if j.state == "run":
                EXPORTS.cancel(j)

    def on_queue(self):
        """Warteschlange hat sich geändert: Zeilen anlegen/aktualisieren, Leisten-Knopf."""
        if not hasattr(self, "q_box"):
            return
        jobs = EXPORTS.jobs
        for jid in [k for k in self._qrows if not any(id(j) == k for j in jobs)]:
            self.q_box.remove(self._qrows.pop(jid)["row"])
        for j in jobs:
            r = self._qrows.get(id(j))
            if r is None:
                r = self._qrows[id(j)] = self.queue_row(j)
                self.q_box.append(r["row"])
            r["bar"].set_visible(j.state == "run")
            r["bar"].set_fraction(j.frac)
            r["state"].set_label(j.status())
            (r["state"].add_css_class if j.state == "fail" else r["state"].remove_css_class)("fail")
            if r["shown"] != j.state:
                r["shown"] = j.state
                self.queue_buttons(j, r["btns"])
        if EXPORTS.hw_broken and self.hw_btn.get_active():
            self.hw_btn.set_active(False)
            EXPORTS.hw_broken = False                        # danach darf man sie wieder einschalten
        self.q_card.set_visible(bool(jobs))
        self.q_clear.set_visible(any(j.state in ("done", "fail", "cancel") for j in jobs))
        run = next((j for j in jobs if j.state == "run"), None)
        waiting = sum(1 for j in jobs if j.state == "wait")
        self.exp_badge.set_visible(bool(run))
        if run:
            self.exp_badge.set_label(f"{I['export']} {int(run.frac * 100)} %" + (f" +{waiting}" if waiting else ""))
        self.export_btn.set_label(I["export"] + ("  In die Warteschlange" if run else "  Exportieren"))

    def queue_row(self, j):
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        row.add_css_class("q-row")
        top = Gtk.Box(spacing=6)
        name = Gtk.Label(label=os.path.basename(j.out), xalign=0, hexpand=True, ellipsize=3, tooltip_text=j.out)
        name.add_css_class("q-name")
        top.append(name)
        btns = Gtk.Box(spacing=4)
        top.append(btns)
        row.append(top)
        bar = Gtk.ProgressBar()
        bar.add_css_class("pb")
        row.append(bar)
        st = Gtk.Label(xalign=0, wrap=True)
        st.add_css_class("q-state")
        row.append(st)
        return {"row": row, "bar": bar, "state": st, "btns": btns, "shown": None}

    def queue_buttons(self, j, box):
        while (w := box.get_first_child()):
            box.remove(w)
        if j.state in ("wait", "run"):
            box.append(self.button("󰜺", lambda: EXPORTS.cancel(j), "Abbrechen – die halbe Datei wird gelöscht"))
            return
        if j.state == "done":
            box.append(self.button("󰈈", lambda: self.tab.load_path(j.out), "In Scourge öffnen und durchleuchten"))
            box.append(self.button("󰉋", lambda: Gtk.FileLauncher(file=Gio.File.new_for_path(j.out)).open_containing_folder(
                self.tab.win, None, None), "Im Dateimanager zeigen"))
        box.append(self.button("󰅖", lambda: EXPORTS.remove(j), "Aus der Liste nehmen"))

    # ----- Vollbild-Vorschau
    def toggle_fullscreen(self):
        if self.fs:
            return self.fs.close()
        if not self.sources:
            return self.tab.notify("Erst ein Video laden.")
        self.fs = FullPreview(self)
        self.fs.present()


# ================= Export-Warteschlange =================
class ExportSnap:
    """Eingefrorener Projektstand; rechnet die ffmpeg-Argumente mit denselben Funktionen wie die Seite."""
    length = CutterPage.length
    first_video = CutterPage.first_video
    out_size = CutterPage.out_size
    out_fps = CutterPage.out_fps
    build_cmd = CutterPage.build_cmd
    links = CutterPage.links
    full_frame = CutterPage.full_frame
    has_v, has_a, alinks = CutterPage.has_v, CutterPage.has_a, CutterPage.alinks
    fx_chain = CutterPage.fx_chain
    zone, alane, lane_off = CutterPage.zone, CutterPage.alane, CutterPage.lane_off
    shown, heard = CutterPage.shown, CutterPage.heard

    def keep_audio(self):
        return self.audio


class ExportJob:
    def __init__(self, snap, out, fmt_i, hw, kbit, target, cover_t, title, notify):
        self.snap, self.out, self.fmt_i = snap, out, fmt_i
        self.hw, self.kbit, self.target, self.cover_t = hw, kbit, target, cover_t
        self.title, self.notify = title, notify
        self.state = "wait"            # wait, run, done, fail, cancel
        self.frac, self.elapsed, self.passinfo, self.msg = 0.0, 0.0, "", ""
        self.proc = None
        self.cancelled = False

    def status(self):
        if self.state == "wait":
            return "Wartet …"
        if self.state == "run":
            f, el, total = self.frac, self.elapsed, max(self.snap.dur, 0.1)
            t = f"{int(f * 100)} %"
            t += (f" · noch {fmt(el / f * (1 - f), False)} · {f * total / el:.1f}× Echtzeit" if f > 0.02 and el > 2
                  else " · wird vorbereitet …")
            return t + self.passinfo
        if self.state == "done":
            return f"Fertig · {os.path.getsize(self.out) / 1e6:.1f} MB" + (" · " + self.msg if self.msg else "") \
                if os.path.exists(self.out) else "Fertig (Datei nicht mehr da)"
        if self.state == "cancel":
            return "Abgebrochen"
        return "Fehlgeschlagen: " + self.msg


class ExportQueue:
    """Ein Export nach dem anderen (jeder nutzt alle Kerne), unabhängig von Seite, Projekt und Fenster."""

    def __init__(self):
        self.jobs = []
        self.hw_broken = False         # Grafikkarte ist einmal gescheitert → Kacheln ausschalten
        self._listeners = []
        self._thread = None
        atexit.register(self.kill_all)

    def listen(self, method):
        self._listeners.append(weakref.WeakMethod(method))

    def changed(self):
        def run():
            alive = []
            for ref in self._listeners:
                m = ref()
                if m is not None:
                    alive.append(ref)
                    try:
                        m()
                    except Exception:
                        pass
            self._listeners = alive
            return False
        GLib.idle_add(run)

    def busy(self):
        return any(j.state in ("wait", "run") for j in self.jobs)

    def add(self, job):
        self.jobs.append(job)
        self.changed()
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def cancel(self, job):
        job.cancelled = True
        if job.state == "wait":
            job.state = "cancel"
        elif job.proc and job.proc.poll() is None:
            job.proc.terminate()
        self.changed()

    def remove(self, job):
        if job.state not in ("wait", "run"):
            self.jobs.remove(job)
            self.changed()

    def clear_done(self):
        self.jobs = [j for j in self.jobs if j.state in ("wait", "run")]
        self.changed()

    def kill_all(self):
        """Beim Beenden von Scourge: laufendes ffmpeg stoppen, halbe Datei weg."""
        for j in self.jobs:
            if j.proc and j.proc.poll() is None:
                j.proc.kill()
                try:
                    os.unlink(self._tmp(j))
                    os.unlink(self._ref(j))
                except OSError:
                    pass

    @staticmethod
    def _tmp(j):
        return j.out + ".part" + os.path.splitext(j.out)[1]

    def _loop(self):
        while True:
            job = next((j for j in self.jobs if j.state == "wait"), None)
            if job is None:
                return
            job.state = "run"
            self.changed()
            try:
                self._run(job)
            except Exception as e:                       # nie die Schlange anhalten
                job.state, job.msg = "fail", str(e)[:120]
            self.changed()
            self._announce(job)

    def _encode(self, job, hw, kbit):
        snap = job.snap
        args, total = snap.build_cmd(job.out, job.fmt_i, hw, kbit)
        inputs = ffmpeg_inputs(snap.sources)
        cmd = ["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1"] + inputs + args + [self._tmp(job)]
        if hw:                                               # kleine Vergleichsbilder aus derselben Kette, ohne Grafikkarte
            job.ref_step = ref_step(total, snap.out_fps())
            cmd += ["-map", "[ref]", "-t", f"{total:.3f}", "-fps_mode", "passthrough", "-f", "rawvideo", self._ref(job)]
        t0 = time.monotonic()
        job.frac = 0.0
        p = job.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        last = 0.0
        for line in p.stdout:
            if line.startswith("out_time_us=") and total:
                try:
                    job.frac = min(0.99, int(line.split("=")[1]) / 1e6 / total)
                except ValueError:
                    continue
                job.elapsed = time.monotonic() - t0
                if job.elapsed - last > 0.25:            # Anzeige höchstens 4×/s
                    last = job.elapsed
                    self.changed()
        err = p.stderr.read()
        return p.wait() == 0 and not job.cancelled, err

    @staticmethod
    def _ref(j):
        return j.out + ".part.ref"

    def _hw_clean(self, job, tmp):
        """Sieht der Grafikkarten-Export aus wie die Vergleichsbilder? ffmpeg meldet Bildmüll nicht als Fehler."""
        import numpy as np
        ref = np.fromfile(self._ref(job), np.uint8)
        size = REF_W * REF_H * 3
        n, bad, fps = len(ref) // size, 0, job.snap.out_fps()
        for k in range(n):
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, (k * job.ref_step - 0.5) / fps):.4f}", "-i", tmp,
                                "-frames:v", "1", "-vf", REF_VF, "-f", "rawvideo", "-"], capture_output=True)
            img = np.frombuffer(r.stdout, np.uint8)
            if len(img) != size or np.mean((img.astype(float) - ref[k * size:(k + 1) * size]) ** 2) > 255 ** 2 / 10 ** 1.5:
                bad += 1                                     # unter 15 dB: heil sind es > 30, Müll um 5
        return n > 0 and bad * 4 < n

    def _run(self, job):
        try:
            self._export(job)
        finally:
            if os.path.exists(self._ref(job)):
                os.unlink(self._ref(job))

    def _export(self, job):
        tmp, out = self._tmp(job), job.out
        hw, kbit, note = job.hw, job.kbit, ""
        ok, err = self._encode(job, hw, kbit)
        if not ok and hw and not job.cancelled:             # Grafikkarte klappt nicht → normal und merken
            note, hw = "Grafikkarte ging nicht, normal exportiert", False     # z. B. Größe nicht unterstützt: nur dieser Export
            ok, err = self._encode(job, hw, kbit)
        elif ok and hw and not job.cancelled and not self._hw_clean(job, tmp):
            note = "Grafikkarte lieferte kein sauberes Bild, normal exportiert"
            hw, self.hw_broken = False, True
            try:
                import settings_menu
                settings_menu.put("cutter_vaapi", False)
            except Exception:
                pass
            ok, err = self._encode(job, hw, kbit)
        for n in range(2):                                   # Zielgröße überschritten → kleiner nachkodieren
            if not (ok and job.target and os.path.getsize(tmp) > job.target):
                break
            kbit = kbit * job.target / os.path.getsize(tmp) * 0.93
            job.passinfo = f" · {n + 2}. Durchgang (kleiner)"
            ok, err = self._encode(job, hw, kbit)
        if job.cancelled:
            job.state = "cancel"
        elif ok:
            os.replace(tmp, out)
            if job.cover_t is not None:
                jpg = os.path.splitext(out)[0] + "-titelbild.jpg"
                hdr_out = job.snap.proj["hdr"] and job.fmt_i == 0
                vf = ["-vf", TONEMAP + ",format=yuvj420p"] if hdr_out else []
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss",
                                    f"{min(job.cover_t, max(job.snap.dur - 0.05, 0)):.3f}", "-i", out,
                                    "-frames:v", "1", "-q:v", "2"] + vf + [jpg], capture_output=True)
                note = ", ".join(x for x in (note, "Titelbild gespeichert" if r.returncode == 0 else "Titelbild ging nicht") if x)
            job.state, job.msg, job.frac = "done", note, 1.0
        else:
            job.state, job.msg = "fail", (note + ": " if note else "") + ((err or "").strip().splitlines() or ["?"])[-1][:120]
        if not ok and os.path.exists(tmp):
            os.unlink(tmp)

    def _announce(self, job):
        """Meldung im Scourge-Tab des Projekts und – falls das Fenster zu ist – als Systembenachrichtigung."""
        name = os.path.basename(job.out)
        text = {"done": f"Exportiert: {name}" + (f" ({os.path.getsize(job.out) / 1e6:.1f} MB)" if os.path.exists(job.out) else ""),
                "fail": f"Export fehlgeschlagen: {name}", "cancel": f"Export abgebrochen: {name}"}.get(job.state)
        if not text:
            return

        def show():
            n = job.notify() if job.notify else None
            if n:
                try:
                    n(text)
                except Exception:
                    pass
            app = Gio.Application.get_default()
            win = app.get_active_window() if isinstance(app, Gtk.Application) else None
            if app and job.state != "cancel" and not (win and win.get_visible() and win.is_active()):
                note = Gio.Notification.new("Scourge")
                note.set_body(text)
                app.send_notification(f"export-{id(job)}", note)
            return False
        GLib.idle_add(show)


REF_N, REF_W, REF_H = 12, 96, 96        # Vergleichsbilder für den Grafikkarten-Export
REF_VF = f"scale={REF_W}:{REF_H}:flags=area,format=yuv444p"


def ref_step(total, fps):
    return max(1, int(total * fps / REF_N))


EXPORTS = ExportQueue()


# ================= Vollbild-Vorschau =================
class FullPreview(Gtk.Window):
    """Vorschau im Vollbild (bei zwei Bildschirmen auf dem anderen): gleiches Video, gleicher Look, Projektrahmen,
    Raster/sichere Zone. Tasten gehen an den Schnitt weiter (Leertaste, J/K/L, Pfeile); Esc/Umschalt+F schließt."""

    def __init__(self, page):
        super().__init__(title="Scourge – Vorschau")
        self.page = page
        self.add_css_class("fs-win")
        self.pic = Stage(page, can_shrink=True, hexpand=True, vexpand=True)
        self.pic.outline = False
        _MIRRORS.add(self.pic)
        self.grid = Gtk.DrawingArea(can_target=False)
        self.grid.set_draw_func(lambda a, cr, w, h: page.grid_btn.get_active() and page.draw_grid(a, cr, w, h))
        inner = Gtk.Overlay(child=self.pic)
        inner.add_overlay(self.grid)
        self.frame = Gtk.AspectFrame(obey_child=False, child=inner, hexpand=True, vexpand=True)
        outer = Gtk.Overlay(child=self.frame)
        self.hint = Gtk.Label(label="Esc schließt · Leertaste spielt · G Raster", halign=Gtk.Align.CENTER,
                              valign=Gtk.Align.END, margin_bottom=24)
        self.hint.add_css_class("fs-hint")
        outer.add_overlay(self.hint)
        self.set_child(outer)
        self.sync()
        self.pic.set_paintable(page.picture.get_paintable() or getattr(page, "_saved_pic", None))
        self.pic.set_layers(list(page.picture.layers))
        self.pic.set_grade(page.grade)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        click = Gtk.GestureClick()
        click.connect("pressed", lambda g, n, *_: n == 2 and self.close())
        self.add_controller(click)
        mot = Gtk.EventControllerMotion()
        mot.connect("motion", lambda *_: self.flash_hint())
        self.add_controller(mot)
        self.connect("close-request", self.on_close)
        self._hint_id = None
        self.flash_hint()
        disp = Gdk.Display.get_default()
        mons = [disp.get_monitors().get_item(i) for i in range(disp.get_monitors().get_n_items())]
        here = disp.get_monitor_at_surface(page.get_native().get_surface()) if page.get_native() else None
        other = next((m for m in mons if m != here), None)
        if other is not None:
            self.fullscreen_on_monitor(other)
        else:
            self.fullscreen()

    def sync(self):
        W, H = self.page.out_size()
        self.frame.set_ratio(W / H)
        self.pic.set_content_fit(Gtk.ContentFit.COVER if self.page.proj["fill"] else Gtk.ContentFit.CONTAIN)
        self.grid.queue_draw()

    def flash_hint(self):
        self.hint.set_visible(True)
        if self._hint_id:
            GLib.source_remove(self._hint_id)
        self._hint_id = GLib.timeout_add(2000, self._hide_hint)

    def _hide_hint(self):
        self._hint_id = None
        self.hint.set_visible(False)
        return False

    def on_key(self, ctrl, keyval, code, mods):
        k = Gdk.keyval_name(keyval) or ""
        if k == "Escape" or (k.lower() == "f" and mods & Gdk.ModifierType.SHIFT_MASK) or k == "F11":
            self.close()
            return True
        return self.page.on_key(ctrl, keyval, code, mods)

    def on_close(self, *_):
        if self._hint_id:
            GLib.source_remove(self._hint_id)
            self._hint_id = None
        self.pic.set_layers([])
        self.pic.set_paintable(None)
        _MIRRORS.discard(self.pic)
        if self.page.fs is self:
            self.page.fs = None
        return False
