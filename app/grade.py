# Farb-Looks für den Video-Schnitt. Ein Look ist eine Kette: (optional) .cube-LUT → affine Farbmatrix (3×3 + Versatz)
# → Kurven je Kanal mit 8 Stützpunkten (Film-Kurve, Farbe in Schatten/Lichtern). Die Vorschau rechnet die Kette live
# auf der GPU (GTK-Farbmatrix + Component-Transfer; mehr als 8 Stützpunkte schafft GTK nicht auf der GPU), der Export
# als exakt berechnete 3D-LUT (ffmpeg lut3d) – deshalb sieht der Export aus wie die Vorschau. Eine importierte LUT wird
# für die Vorschau durch Matrix + Kurven angenähert, im Export exakt angewandt. Dazu Vignette, Körnung, Kinobalken.
import colorsys, hashlib, math, os

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gsk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Graphene, Gsk, Gtk

# Regler: Schlüssel, Name, min, max, neutral
SLIDERS = [("exp", "Belichtung", -1.0, 1.0, 0.0), ("con", "Kontrast", 0.5, 1.8, 1.0),
           ("sat", "Sättigung", 0.0, 2.0, 1.0), ("temp", "Temperatur", -1.0, 1.0, 0.0),
           ("tint", "Tönung", -1.0, 1.0, 0.0), ("fade", "Verblassen", 0.0, 0.3, 0.0),
           ("curve", "Film-Kurve", 0.0, 1.0, 0.0),
           ("sh_amt", "Schatten-Farbe", 0.0, 1.0, 0.0), ("sh_hue", "Schatten-Ton", 0.0, 360.0, 195.0),
           ("hl_amt", "Lichter-Farbe", 0.0, 1.0, 0.0), ("hl_hue", "Lichter-Ton", 0.0, 360.0, 38.0),
           ("vig", "Vignette", 0.0, 1.0, 0.0), ("grain", "Körnung", 0.0, 1.0, 0.0)]
NEUTRAL = {k: v for k, _, _, _, v in SLIDERS} | {"bars": False, "mix": None, "lut": None, "lut_mix": 1.0}
COLOR_KEYS = ("exp", "con", "sat", "temp", "tint", "fade", "curve", "sh_amt", "hl_amt")
TABLE_N = 8                       # Stützpunkte je Kanal (GTK-Grenze für die GPU)
CUBE_N = 33
LOOK_DIR = os.path.expanduser("~/.cache/scourge/looks")
LUT_DIR = os.path.expanduser("~/.config/scourge/luts")

# Kanalmischer (Zeilen summieren je ~1, damit Grau grau bleibt) – verschiebt Farbtöne, nicht Helligkeit
TEAL_ORANGE = [[1.18, -0.12, -0.06], [-0.06, 1.04, 0.02], [-0.16, 0.20, 0.96]]
MATRIX_GREEN = [[0.90, 0.15, -0.05], [0.05, 1.00, -0.05], [-0.05, 0.20, 0.85]]
WARM_FILM = [[1.06, -0.02, -0.04], [0.02, 1.00, -0.02], [-0.04, 0.06, 0.98]]

PRESETS = {   # Film-Kurve + getrennte Farbe in Schatten/Lichtern statt nur Matrix – wie beim Colorgrading
    "Neutral": {},
    "Kino-Film": {"curve": 0.55, "sh_amt": 0.35, "sh_hue": 195, "hl_amt": 0.3, "hl_hue": 38, "sat": 0.95, "fade": 0.02,
                  "vig": 0.25, "grain": 0.15},
    "Teal & Orange": {"curve": 0.45, "sh_amt": 0.6, "sh_hue": 190, "hl_amt": 0.5, "hl_hue": 30, "sat": 1.08,
                      "mix": TEAL_ORANGE, "vig": 0.3, "bars": True},
    "Blockbuster": {"curve": 0.65, "sh_amt": 0.5, "sh_hue": 200, "hl_amt": 0.35, "hl_hue": 35, "con": 1.1, "sat": 0.9,
                    "exp": -0.1, "vig": 0.5, "grain": 0.15, "bars": True},
    "Weich & hell": {"fade": 0.07, "curve": 0.25, "sat": 0.85, "exp": 0.1, "hl_amt": 0.25, "hl_hue": 40,
                     "sh_amt": 0.2, "sh_hue": 200},
    "Golden Hour": {"temp": 0.5, "tint": 0.1, "sat": 1.12, "curve": 0.35, "hl_amt": 0.4, "hl_hue": 40, "exp": 0.05,
                    "vig": 0.25},
    "Vintage-Film": {"mix": WARM_FILM, "fade": 0.09, "sat": 0.8, "temp": 0.25, "con": 0.92, "curve": 0.2,
                     "sh_amt": 0.3, "sh_hue": 165, "hl_amt": 0.35, "hl_hue": 45, "grain": 0.4, "vig": 0.3},
    "Moody": {"exp": -0.2, "sat": 0.7, "curve": 0.5, "sh_amt": 0.45, "sh_hue": 200, "hl_amt": 0.2, "hl_hue": 30,
              "fade": 0.05, "vig": 0.6, "bars": True},
    "Nacht": {"exp": -0.25, "temp": -0.4, "sat": 0.8, "curve": 0.55, "sh_amt": 0.55, "sh_hue": 195, "hl_amt": 0.2,
              "hl_hue": 45, "vig": 0.5},
    "Nordisch kühl": {"temp": -0.45, "sat": 0.75, "curve": 0.3, "sh_amt": 0.35, "sh_hue": 210, "fade": 0.04},
    "Bleach Bypass": {"sat": 0.45, "con": 1.35, "curve": 0.4, "exp": -0.05, "temp": -0.1, "vig": 0.4},
    "Noir": {"sat": 0.0, "curve": 0.7, "con": 1.2, "exp": -0.1, "vig": 0.7, "grain": 0.35, "bars": True},
    "Pastell": {"fade": 0.12, "con": 0.85, "sat": 0.85, "exp": 0.15, "hl_amt": 0.25, "hl_hue": 330, "sh_amt": 0.2,
                "sh_hue": 190},
    "Matrix": {"mix": MATRIX_GREEN, "curve": 0.4, "sat": 0.8, "tint": -0.8, "sh_amt": 0.4, "sh_hue": 130, "vig": 0.4},
    "Insta Pop": {"sat": 1.35, "curve": 0.35, "exp": 0.05, "temp": 0.08},
}


def look(name_or_dict):
    d = PRESETS.get(name_or_dict, {}) if isinstance(name_or_dict, str) else name_or_dict
    return NEUTRAL | d


def is_neutral(g):
    return (all(abs(g.get(k, NEUTRAL[k]) - NEUTRAL[k]) < 1e-3 for k in COLOR_KEYS) and not g.get("mix")
            and not (g.get("lut") and g.get("lut_mix", 1) > 0.001))


def _mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _then(first, second):
    """Erst first, dann second anwenden: (M, o) mit out = M·in + o."""
    (M1, o1), (M2, o2) = first, second
    return _mul(M2, M1), [sum(M2[i][k] * o1[k] for k in range(3)) + o2[i] for i in range(3)]


def _diag(a, b, c, o=0.0):
    return [[a, 0, 0], [0, b, 0], [0, 0, c]], [o, o, o]


def matrix(g):
    """Look → (3×3, Versatz) auf sRGB-Werten 0…1."""
    e = 2 ** g["exp"]
    t, ti = g["temp"] * 0.18, g["tint"] * 0.1
    s, c, f = g["sat"], g["con"], g["fade"]
    L = (0.2126, 0.7152, 0.0722)
    sat = [[(1 - s) * L[j] + (s if i == j else 0) for j in range(3)] for i in range(3)], [0, 0, 0]
    m = _diag(e * (1 + t), e * (1 - ti), e * (1 - t))
    if g.get("mix"):
        m = _then(m, (g["mix"], [0, 0, 0]))
    m = _then(m, sat)
    m = _then(m, _diag(c, c, c, 0.5 * (1 - c)))          # Kontrast um Mittelgrau
    return _then(m, _diag(1 - f, 1 - f, 1 - f, f))        # Verblassen: Schwarz wird angehoben


def _hue_vec(h):
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360, 1, 1)
    m = (r + g + b) / 3
    return (r - m, g - m, b - m)


def tables(g):
    """Kurven je Kanal (TABLE_N Stützpunkte, Eingang i/(N−1)): Film-S-Kurve + Farbe in Schatten/Lichtern."""
    out = [[], [], []]
    a = 6.0
    sig = lambda x: 1 / (1 + math.exp(-x))
    lo, hi = sig(-a / 2), sig(a / 2)
    vs, vh = _hue_vec(g.get("sh_hue", 195)), _hue_vec(g.get("hl_hue", 38))
    for i in range(TABLE_N):
        v = i / (TABLE_N - 1)
        y = v + g.get("curve", 0) * ((sig(a * (v - 0.5)) - lo) / (hi - lo) - v)
        for c in range(3):
            yc = y + 0.35 * (g.get("sh_amt", 0) * vs[c] * (1 - v) ** 2 + g.get("hl_amt", 0) * vh[c] * v ** 2)
            out[c].append(max(0.0, min(1.0, yc)))
    return out


def _identity_tables():
    return [[i / (TABLE_N - 1) for i in range(TABLE_N)] for _ in range(3)]


def parse_cube(path):
    """.cube-Datei (3D) → (N, numpy-Feld [b][g][r][3]) im Bereich 0…1."""
    import numpy as np
    n, lo, hi, vals = None, [0.0] * 3, [1.0] * 3, []
    for line in open(path, errors="ignore"):
        t = line.strip().split()
        if not t or t[0].startswith("#") or t[0] == "TITLE":
            continue
        if t[0] == "LUT_3D_SIZE":
            n = int(t[1])
        elif t[0] == "DOMAIN_MIN":
            lo = [float(x) for x in t[1:4]]
        elif t[0] == "DOMAIN_MAX":
            hi = [float(x) for x in t[1:4]]
        elif t[0] == "LUT_1D_SIZE":
            raise ValueError("Nur 3D-LUTs (.cube mit LUT_3D_SIZE)")
        elif len(t) == 3:
            try:
                vals.append([float(x) for x in t])
            except ValueError:
                pass
    if not n or len(vals) != n ** 3:
        raise ValueError("Keine gültige 3D-LUT")
    arr = np.array(vals).reshape(n, n, n, 3)            # Reihenfolge: R ändert sich am schnellsten → [b][g][r]
    return n, (arr - np.array(lo)) / (np.array(hi) - np.array(lo))


def _sample_cube(n, arr, x):
    """Trilineare Abfrage: x (k×3, 0…1) → (k×3)."""
    import numpy as np
    p = np.clip(x, 0, 1) * (n - 1)
    i0 = np.clip(np.floor(p).astype(int), 0, n - 2)
    f = p - i0
    out = 0
    for dr in (0, 1):
        for dg in (0, 1):
            for db in (0, 1):
                w = ((f[:, 0] if dr else 1 - f[:, 0]) * (f[:, 1] if dg else 1 - f[:, 1]) * (f[:, 2] if db else 1 - f[:, 2]))
                out = out + w[:, None] * arr[i0[:, 2] + db, i0[:, 1] + dg, i0[:, 0] + dr]
    return out


_LUT_FIT = {}


def lut_fit(path):
    """Annäherung einer LUT für die Vorschau: affine Matrix (kleinste Quadrate) + Kurven je Kanal auf dem Rest."""
    import numpy as np
    key = (path, os.path.getmtime(path))
    if key in _LUT_FIT:
        return _LUT_FIT[key]
    n, arr = parse_cube(path)
    g = np.linspace(0, 1, 9)
    X = np.array([(r, gg, b) for b in g for gg in g for r in g])
    Y = _sample_cube(n, arr, X)
    A = np.hstack([X, np.ones((len(X), 1))])
    W, *_ = np.linalg.lstsq(A, Y, rcond=None)
    M, o = W[:3].T, W[3]
    P = np.clip(A @ W, 0, 1)
    nodes = np.linspace(0, 1, TABLE_N)
    tabs = []
    for c in range(3):                                   # Kurve: P→Y je Kanal über Dreiecks-Basis (stückweise linear)
        B = np.maximum(0, 1 - np.abs(P[:, c][:, None] - nodes[None, :]) * (TABLE_N - 1))
        w_, *_ = np.linalg.lstsq(B.T @ B + 1e-3 * np.eye(TABLE_N), B.T @ Y[:, c], rcond=None)
        tabs.append([float(v) for v in np.clip(np.maximum.accumulate(w_), 0, 1)])
    res = (M.tolist(), o.tolist(), tabs)
    _LUT_FIT[key] = res
    return res


def preview_ops(g):
    """Kette für die Vorschau in Anwendungsreihenfolge: [("m", M, o) | ("t", tabellen), …]."""
    ops = []
    if g.get("lut") and g.get("lut_mix", 1) > 0.001 and os.path.exists(g["lut"]):
        k = g.get("lut_mix", 1)
        try:
            M, o, tabs = lut_fit(g["lut"])
            ops.append(("m", [[(1 - k) * (i == j) + k * M[i][j] for j in range(3)] for i in range(3)], [k * x for x in o]))
            ops.append(("t", [[(1 - k) * (i / (TABLE_N - 1)) + k * t[i] for i in range(TABLE_N)] for t in tabs]))
        except (OSError, ValueError):
            pass
    if any(abs(g.get(k, NEUTRAL[k]) - NEUTRAL[k]) > 1e-3 for k in ("exp", "con", "sat", "temp", "tint", "fade")) or g.get("mix"):
        ops.append(("m",) + tuple(matrix(g)))
    if any(g.get(k, 0) > 1e-3 for k in ("curve", "sh_amt", "hl_amt")):
        ops.append(("t", tables(g)))
    return ops


def apply_chain(g, X):
    """Die Kette exakt auf Farben anwenden (numpy k×3, 0…1) – für die Export-LUT. LUT hier exakt, nicht angenähert."""
    import numpy as np
    X = np.array(X, dtype=float)
    if g.get("lut") and g.get("lut_mix", 1) > 0.001 and os.path.exists(g["lut"]):
        n, arr = parse_cube(g["lut"])
        X = X + g.get("lut_mix", 1) * (_sample_cube(n, arr, X) - X)
    for op in preview_ops(g | {"lut": None}):
        if op[0] == "m":
            X = np.clip(X @ np.array(op[1]).T + np.array(op[2]), 0, 1)
        else:
            nodes = np.linspace(0, 1, TABLE_N)
            X = np.stack([np.interp(X[:, c], nodes, op[1][c]) for c in range(3)], axis=1)
    return np.clip(X, 0, 1)


def build_cube(g):
    """Look als 3D-LUT-Datei (zwischengespeichert) für ffmpeg lut3d."""
    import numpy as np
    key = repr(sorted((k, g.get(k)) for k in list(COLOR_KEYS) + ["sh_hue", "hl_hue", "mix", "lut", "lut_mix"]))
    if g.get("lut") and os.path.exists(g["lut"]):
        key += str(os.path.getmtime(g["lut"]))
    out = os.path.join(LOOK_DIR, hashlib.md5(key.encode()).hexdigest()[:16] + ".cube")
    if os.path.exists(out):
        return out
    v = np.linspace(0, 1, CUBE_N)
    X = np.array([(r, gg, b) for b in v for gg in v for r in v])
    Y = apply_chain(g, X)
    os.makedirs(LOOK_DIR, exist_ok=True)
    with open(out + ".part", "w") as f:
        f.write(f"LUT_3D_SIZE {CUBE_N}\n")
        f.writelines(f"{r:.6f} {gg:.6f} {b:.6f}\n" for r, gg, b in Y)
    os.replace(out + ".part", out)
    return out


def ffmpeg_color(g):
    """Farbteil des Looks für ffmpeg (LUT + Matrix + Kurven als eine 3D-LUT) – leer, wenn neutral."""
    return f"format=rgb48le,lut3d=file='{build_cube(g)}':interp=tetrahedral" if not is_neutral(g) else ""


def vignette_mask(g, w, h):
    """Vignette als PNG-Maske (schwarz mit Alpha), genau wie der Verlauf in der Vorschau: 0 bis 40 % des Radius,
    dann linear bis zur Ecke auf min(1, 0,4 + 0,9·Stärke)."""
    import numpy as np
    from PIL import Image
    amax = min(1.0, 0.4 + 0.9 * g["vig"])
    out = os.path.join(LOOK_DIR, f"vignette-{w}x{h}-{amax:.3f}.png")
    if os.path.exists(out):
        return out
    y, x = np.mgrid[0:h, 0:w]
    r = np.sqrt(((x + 0.5 - w / 2) / (w / 2 * math.sqrt(2))) ** 2 + ((y + 0.5 - h / 2) / (h / 2 * math.sqrt(2))) ** 2)
    a = np.clip((r - 0.4) / 0.6, 0, 1) * amax
    im = np.zeros((h, w, 4), np.uint8)
    im[..., 3] = (a * 255).round()
    os.makedirs(LOOK_DIR, exist_ok=True)
    Image.fromarray(im, "RGBA").save(out + ".part.png")
    os.replace(out + ".part.png", out)
    return out


def ffmpeg_post(g, w, h):
    """Nach der Vignette: Körnung und Kinobalken."""
    parts = []
    if g["grain"] > 0.01:
        parts.append(f"noise=alls={int(4 + g['grain'] * 22)}:allf=t+u")
    if g["bars"]:
        bh = max(0, round((h - w / 2.39) / 2))
        if bh:
            parts.append(f"drawbox=x=0:y=0:w=iw:h={bh}:c=black:t=fill,drawbox=x=0:y=ih-{bh}:w=iw:h={bh}:c=black:t=fill")
    return ",".join(parts)


def ffmpeg_graph(g, w, h, fps, src, dst, tail):
    """Ganzer Look als Filtergraph-Teile: src → Farbe → Vignette (Maske, wie Vorschau) → Körnung/Balken → tail → dst."""
    col = ffmpeg_color(g)
    post = ffmpeg_post(g, w, h)
    if g["vig"] <= 0.01:
        return [f"{src}{','.join(x for x in (col, post, tail) if x) or 'null'}{dst}"]
    # Nach der LUT erst ins Zielformat (tail: format + Farbangaben), dann die Maske darüber.
    return [f"{src}{','.join(x for x in (col, tail) if x)}[_lk1]",
            f"movie=filename='{vignette_mask(g, w, h)}':loop=0,setpts=N/({fps:.3f}*TB),format=yuva420p[_lkv]",
            # festes Format: „auto“ rechnete im echten Export falsch um (9,7 statt 1,2 Abweichung)
            f"[_lk1][_lkv]overlay=eof_action=pass:shortest=1:format={'yuv420p10' if 'p10' in tail else 'yuv420'}"
            f"{',' + post if post else ''},{tail}{dst}"]


def push_op(snap, op):
    if op[0] == "m":
        M, o = op[1], op[2]
        # GTK rechnet Zeilenvektor × Matrix → transponiert übergeben
        fl = [M[i][j] if i < 3 and j < 3 else float(i == j) for j in range(4) for i in range(4)]
        snap.push_color_matrix(Graphene.Matrix().init_from_float(fl), Graphene.Vec4().init(*o, 0))
    else:
        t = [Gsk.ComponentTransfer.new_table(x) for x in op[1]]
        snap.push_component_transfer(t[0], t[1], t[2], Gsk.ComponentTransfer.new_identity())


class GradedPicture(Gtk.Picture):
    """Gtk.Picture mit Look live: Farbmatrix + Vignette + Kinobalken (Körnung nur im Export)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.grade = look("Neutral")

    def set_grade(self, g):
        self.grade = g
        self.queue_draw()

    def draw_content(self, snap):
        """Das eigentliche Bild (Unterklassen zeichnen hier mehrere Ebenen)."""
        Gtk.Picture.do_snapshot(self, snap)

    def has_content(self):
        return self.get_paintable() is not None

    def _content_rect(self):
        W, H = self.get_width(), self.get_height()
        p = self.get_paintable()
        ar = p.get_intrinsic_aspect_ratio() if p else 0
        if not ar or self.get_content_fit() == Gtk.ContentFit.COVER:
            return 0, 0, W, H
        w, h = (W, W / ar) if W / H < ar else (H * ar, H)
        return (W - w) / 2, (H - h) / 2, w, h

    def do_snapshot(self, snap):
        g = self.grade
        if is_neutral(g) and g["vig"] < 0.01 and not g["bars"]:
            return self.draw_content(snap)
        ops = preview_ops(g) if not is_neutral(g) else []
        for op in reversed(ops):                         # zuerst gepusht = zuletzt angewandt
            push_op(snap, op)
        self.draw_content(snap)
        for _ in ops:
            snap.pop()
        if not self.has_content():
            return
        x, y, w, h = self._content_rect()
        if g["vig"] > 0.01:
            stops = [Gsk.ColorStop(), Gsk.ColorStop(), Gsk.ColorStop()]
            for st, (off, a) in zip(stops, ((0.0, 0), (0.4, 0), (1.0, min(1.0, 0.4 + 0.9 * g["vig"])))):
                st.offset = off
                st.color = Gdk.RGBA(red=0, green=0, blue=0, alpha=a)
            r = Graphene.Rect().init(x, y, w, h)
            snap.append_radial_gradient(r, Graphene.Point().init(x + w / 2, y + h / 2), w / 2 * math.sqrt(2),
                                        h / 2 * math.sqrt(2), 0, 1, stops)
        if g["bars"]:
            bh = max(0.0, (h - w / 2.39) / 2)
            black = Gdk.RGBA(red=0, green=0, blue=0, alpha=1)
            snap.append_color(black, Graphene.Rect().init(x, y, w, bh))
            snap.append_color(black, Graphene.Rect().init(x, y + h - bh, w, bh))


if __name__ == "__main__":       # Selbsttest: neutral = Einheit, Grau bleibt grau beim Teal-Orange-Mischer
    M, o = matrix(look("Neutral"))
    assert all(abs(M[i][j] - (i == j)) < 1e-9 for i in range(3) for j in range(3)) and o == [0, 0, 0]
    for row in TEAL_ORANGE + MATRIX_GREEN + WARM_FILM:
        assert abs(sum(row) - 1) < 1e-6, row
    M, o = matrix(look("Noir"))
    assert abs(M[0][0] - M[1][0]) < 1e-9          # schwarzweiß: alle Kanäle gleich
    print("ok")
