# Lebenslauf: Abschnitte als Formular ausfüllen, scourge setzt daraus eine A4-PDF im Stil „Kompakt“
# (Hauptspalte links, graue Seitenspalte rechts mit Foto, Daten/Etiketten in IBM Plex Mono).
# Drei Abschnittsarten: Stationen (Zeitraum, Titel, Ort, Stichpunkte), Text, Liste (Etikett + Wert).
import datetime, io, json, os

import tools

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo
import cairo

CONF = os.path.expanduser("~/.config/scourge/lebenslauf.json")
PHOTO = os.path.expanduser("~/.config/scourge/lebenslauf-foto.jpg")
PHOTO_SRC = os.path.expanduser("~/.config/scourge/lebenslauf-foto-original.jpg")   # ungeschnitten, für „Ausschnitt verschieben“
CROP0 = [0.5, 0.4, 1.0]     # Mitte x, Mitte y (Anteil am Bild), Zoom; y etwas oben, da sitzt meist der Kopf
FONT_DIR = os.path.join(os.path.dirname(os.path.realpath(__file__)), "fonts", "plex")
SANS, MONO = "IBM Plex Sans", "IBM Plex Mono"

KINDS = {"entries": "stationen", "text": "text", "pairs": "liste"}
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

CV_CSS = """
.cv-page { background: white; box-shadow: 0 1px 4px alpha(black, 0.35); }
.cv-photo { border: 1px solid alpha(@primary, 0.3); }
"""


def _load_fonts():
    """Plex nur für diesen Prozess laden (wie notes-icons.ttf in scourge.py); fehlt es, nimmt Pango Sans/Monospace."""
    if not os.path.isdir(FONT_DIR):
        return
    files = [os.path.join(FONT_DIR, f) for f in sorted(os.listdir(FONT_DIR)) if f.endswith(".ttf")]
    fm = PangoCairo.FontMap.get_default()
    if hasattr(fm, "add_font_file"):
        for f in files:
            fm.add_font_file(f)
        return
    try:
        import ctypes, ctypes.util
        fc = ctypes.CDLL(ctypes.util.find_library("fontconfig") or "libfontconfig.so.1")
        fc.FcConfigGetCurrent.restype = ctypes.c_void_p
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        for f in files:
            fc.FcConfigAppFontAddFile(fc.FcConfigGetCurrent(), f.encode())
    except Exception:
        pass


_load_fonts()


# ---------- Daten ----------

def default_data():
    e = lambda: {"when": "", "what": "", "org": "", "pts": ""}
    return {
        "name": "", "sub": "", "contact": "", "photo": False, "ort": "", "sign": True,
        "sections": [
            {"title": "Profil", "kind": "text", "side": False, "text": ""},
            {"title": "Berufserfahrung", "kind": "entries", "side": False, "items": [e()]},
            {"title": "Ausbildung", "kind": "entries", "side": False, "items": [e()]},
            {"title": "Kenntnisse", "kind": "pairs", "side": True, "items": [{"k": "", "v": ""}]},
            {"title": "Sprachen", "kind": "pairs", "side": True, "items": [{"k": "", "v": ""}]},
            {"title": "Interessen", "kind": "text", "side": True, "text": ""},
        ],
    }


def load():
    try:
        with open(CONF) as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("sections"), list):
            return {**default_data(), **d}
    except (OSError, ValueError):
        pass
    return default_data()


def save(data):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CONF)


def pack_state(data):
    """Zwischenstand als eine Datei: Formulardaten + Original-Foto (base64), damit er auch auf anderem Rechner aufgeht."""
    out = dict(data)
    src = PHOTO_SRC if os.path.exists(PHOTO_SRC) else PHOTO
    if data.get("photo") and os.path.exists(src):
        import base64
        with open(src, "rb") as f:
            out["photo_jpg"] = base64.b64encode(f.read()).decode()
    return out


def unpack_state(d):
    """Gegenstück zu pack_state; wirft ValueError bei fremden Dateien. Foto landet als neues Original."""
    if not isinstance(d, dict) or not isinstance(d.get("sections"), list):
        raise ValueError("kein Lebenslauf-Zwischenstand")
    d = {**default_data(), **d}
    jpg = d.pop("photo_jpg", None)
    if d.get("photo") and jpg:
        import base64
        os.makedirs(os.path.dirname(PHOTO), exist_ok=True)
        with open(PHOTO_SRC, "wb") as f:
            f.write(base64.b64decode(jpg))
        make_photo(d.get("photo_crop") or CROP0)
    elif d.get("photo"):
        d["photo"] = False      # Stand ohne Foto-Daten: lieber ohne als mit fremdem Foto
    return d


def crop_box(ow, oh, cx, cy, z):
    """3:4-Ausschnitt (x, y, b, h) im Bild ow×oh um die Mitte (cx, cy) mit Zoom z, immer ganz im Bild."""
    bw = min(ow, oh * 3 / 4) / max(1.0, z)
    bh = bw * 4 / 3
    x = min(max(cx * ow - bw / 2, 0), ow - bw)
    y = min(max(cy * oh - bh / 2, 0), oh - bh)
    return x, y, bw, bh


assert crop_box(400, 400, 0.5, 0.5, 1) == (50, 0, 300, 400)
assert crop_box(400, 400, 0, 1, 2) == (0, 200, 150, 200)


def set_photo(src):
    """Foto übernehmen: Original (verkleinert) ablegen, dann den Ausschnitt schneiden."""
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    img.thumbnail((2400, 2400), Image.LANCZOS)
    os.makedirs(os.path.dirname(PHOTO), exist_ok=True)
    img.save(PHOTO_SRC, "JPEG", quality=92)
    make_photo(CROP0)


def make_photo(crop):
    """Den gewählten 3:4-Ausschnitt aus dem Original schneiden und als Lebenslauf-Foto speichern."""
    from PIL import Image
    img = Image.open(PHOTO_SRC)
    x, y, bw, bh = crop_box(img.width, img.height, *crop)
    img = img.crop((round(x), round(y), round(x + bw), round(y + bh)))
    img.thumbnail((900, 1200), Image.LANCZOS)
    img.save(PHOTO, "JPEG", quality=90)


def today_de():
    t = datetime.date.today()
    return f"{t.day}. {MONTHS[t.month - 1]} {t.year}"


# ---------- Satz (A4 in pt, Maße aus dem Entwurf: px × 0,75) ----------

W, H = 595.28, 841.89
M_X, M_TOP, M_BOT = 42, 43.5, 40
SIDE_W, GAP = 147, 27
MAIN_W = W - 2 * M_X - SIDE_W - GAP
SIDE_X = W - M_X - SIDE_W
SIDE_PAD = 12
INK, GREY, LIGHT, RULE, SIDE_BG = (0.12, 0.12, 0.12), (0.4, 0.4, 0.4), (0.47, 0.47, 0.47), (0.89, 0.89, 0.89), (0.957, 0.961, 0.965)


class Doc:
    """Zeichnet in eine Folge von Aufnahme-Flächen (eine je Seite); dieselben Seiten gehen in Vorschau und PDF."""

    def __init__(self):
        self.pages = []

    def page(self, n):
        while len(self.pages) <= n:
            self.pages.append(cairo.RecordingSurface(cairo.Content.COLOR_ALPHA, cairo.Rectangle(0, 0, W, H)))
        return cairo.Context(self.pages[n])

    def layout(self, cr, text, font, size, width, color=INK, align=Pango.Alignment.LEFT, spacing=1.3):
        lay = PangoCairo.create_layout(cr)
        fo = cairo.FontOptions(); fo.set_hint_metrics(cairo.HINT_METRICS_OFF); fo.set_hint_style(cairo.HINT_STYLE_NONE)
        PangoCairo.context_set_font_options(lay.get_context(), fo)
        lay.set_font_description(Pango.FontDescription.from_string(f"{font} {size}"))
        lay.set_width(int(width * Pango.SCALE)); lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        lay.set_alignment(align); lay.set_line_spacing(spacing)
        lay.set_text(text, -1)
        lay.color = color
        return lay

    @staticmethod
    def h(lay):
        return lay.get_extents()[1].height / Pango.SCALE

    @staticmethod
    def show(cr, lay, x, y):
        cr.set_source_rgb(*lay.color); cr.move_to(x, y); PangoCairo.show_layout(cr, lay)


class Column:
    """Eine Spalte, die Blöcke untereinander setzt und bei Bedarf auf die nächste Seite umbricht."""

    def __init__(self, doc, x, w, y0, side=False):
        self.doc, self.x, self.w, self.side = doc, x, w, side
        self.n, self.y, self.top = 0, y0, y0

    def block(self, height, draw, keep=0):
        """draw(cr, x, y) zeichnet einen Block der Höhe height; keep = Höhe, die danach mindestens noch passen muss."""
        if self.y + height + keep > H - M_BOT and self.y > M_TOP + 1:
            self.n += 1; self.y = M_TOP
        draw(self.doc.page(self.n), self.x, self.y)
        self.y += height


def _section_blocks(doc, cr, sec, w, side):
    """-> Liste (Höhe, Zeichenfunktion) für einen Abschnitt; die Überschrift bleibt am ersten Eintrag hängen."""
    out = []
    title = (sec.get("title") or "").strip().upper()
    head = doc.layout(cr, title, f"{MONO} Medium", 7.6, w, LIGHT, spacing=1.0) if title else None

    def draw_head(cr, x, y):
        doc.show(cr, head, x, y)
        hy = y + doc.h(head) + 3
        cr.set_source_rgb(*RULE); cr.set_line_width(0.75); cr.move_to(x, hy); cr.line_to(x + w, hy); cr.stroke()
    head_h = doc.h(head) + 9 if head else 0

    kind = sec.get("kind")
    if kind == "text":
        txt = (sec.get("text") or "").strip()
        if txt:
            lay = doc.layout(cr, txt, SANS, 9, w)
            out.append((doc.h(lay), lambda cr, x, y, l=lay: doc.show(cr, l, x, y)))
    elif kind == "entries":
        for it in sec.get("items", []):
            parts = []
            if it.get("when", "").strip():
                parts.append(doc.layout(cr, it["when"].strip(), MONO, 7.9, w, LIGHT, spacing=1.0))
            if it.get("what", "").strip():
                parts.append(doc.layout(cr, it["what"].strip(), f"{SANS} SemiBold", 9, w))
            if it.get("org", "").strip():
                parts.append(doc.layout(cr, it["org"].strip(), SANS, 9, w, GREY))
            pts = [p.strip().lstrip("-•–").strip() for p in (it.get("pts") or "").splitlines() if p.strip()]
            bullets = [doc.layout(cr, p, SANS, 9, w - 11) for p in pts]
            if not parts and not bullets:
                continue
            lead = 2 if it.get("when", "").strip() and len(parts) > 1 else 0     # Luft unter dem Zeitraum
            ph = sum(doc.h(l) for l in parts) + lead
            bh = sum(doc.h(b) + 1 for b in bullets) + (3 if bullets else 0)

            def draw(cr, x, y, parts=parts, bullets=bullets, lead=lead):
                for i, l in enumerate(parts):
                    doc.show(cr, l, x, y); y += doc.h(l) + (lead if i == 0 else 0)
                y += 3 if bullets else 0
                for b in bullets:
                    dot = doc.layout(cr, "•", SANS, 9, 10, GREY)
                    doc.show(cr, dot, x + 2, y); doc.show(cr, b, x + 11, y); y += doc.h(b) + 1
            out.append((ph + bh, draw))
    elif kind == "pairs":
        for it in sec.get("items", []):
            k, v = it.get("k", "").strip(), it.get("v", "").strip()
            if not k and not v:
                continue
            if side:            # Etikett klein darüber, Wert darunter
                kl = doc.layout(cr, k, MONO, 7.5, w, LIGHT, spacing=1.0) if k else None
                vl = doc.layout(cr, v, SANS, 9, w) if v else None
                hk = doc.h(kl) + 1 if kl else 0
                out.append((hk + (doc.h(vl) if vl else 0) + 4,
                            lambda cr, x, y, kl=kl, vl=vl, hk=hk: (kl and doc.show(cr, kl, x, y), vl and doc.show(cr, vl, x, y + hk))))
            else:               # Hauptspalte: zwei Spalten
                kw = 96
                kl = doc.layout(cr, k, MONO, 7.9, kw - 8, LIGHT, spacing=1.0)
                vl = doc.layout(cr, v, SANS, 9, w - kw)
                out.append((max(doc.h(kl), doc.h(vl)) + 3,
                            lambda cr, x, y, kl=kl, vl=vl: (doc.show(cr, kl, x, y + 1.5), doc.show(cr, vl, x + kw, y))))
    if not out:
        return []
    gap = 8.5 if kind == "entries" else 0
    blocks = [(h + gap, d) for h, d in out]
    if head:
        blocks.insert(0, (head_h, draw_head))
    return blocks


def render(data, jpeg=False):
    """-> Liste von RecordingSurfaces (eine je Seite)."""
    doc = Doc()
    cr = doc.page(0)
    cr.set_source_rgb(1, 1, 1); cr.paint()
    sections = data.get("sections", [])
    has_side = bool(data.get("photo") and os.path.exists(PHOTO)) or any(s.get("side") for s in sections)
    main_w = MAIN_W if has_side else W - 2 * M_X

    # Kopf: Name + Untertitel links, Kontakt rechtsbündig in Mono
    contact = "\n".join(l.strip() for l in (data.get("contact") or "").splitlines() if l.strip())
    cl = doc.layout(cr, contact, MONO, 7.9, W * 0.45, (0.27, 0.27, 0.27), Pango.Alignment.RIGHT, 1.45) if contact else None
    cw = min(W * 0.45, cl.get_extents()[1].width / Pango.SCALE + 1) if cl else 0   # so breit wie die längste Zeile
    if cl:
        cl.set_width(int(cw * Pango.SCALE))
    left_w = W - 2 * M_X - (cw + 24 if cl else 0)
    nl = doc.layout(cr, data.get("name") or "", f"{SANS} SemiBold", 22.5, left_w, INK, spacing=1.0)
    sl = doc.layout(cr, data.get("sub") or "", SANS, 9.75, left_w, GREY) if data.get("sub") else None
    doc.show(cr, nl, M_X, M_TOP)
    hy = M_TOP + doc.h(nl)
    if sl:
        doc.show(cr, sl, M_X, hy + 3); hy += 3 + doc.h(sl)
    if cl:
        doc.show(cr, cl, W - M_X - cw, M_TOP + 2); hy = max(hy, M_TOP + 2 + doc.h(cl))
    body_y = hy + 19.5

    main = Column(doc, M_X, main_w, body_y)
    side = Column(doc, SIDE_X + SIDE_PAD, SIDE_W - 2 * SIDE_PAD, body_y + SIDE_PAD, side=True)

    if has_side:            # graue Spalte auf Seite 1 (Folgeseiten bekommen sie unten, wenn dort etwas steht)
        cr.set_source_rgb(*SIDE_BG); cr.rectangle(SIDE_X, body_y - 0, SIDE_W, H - body_y - M_BOT + 12); cr.fill()
    if data.get("photo") and os.path.exists(PHOTO):
        with open(PHOTO, "rb") as f:
            jpg = f.read()
        from PIL import Image
        im = Image.open(io.BytesIO(jpg)).convert("RGBA")
        raw = bytearray(im.tobytes("raw", "BGRA"))     # cairo ARGB32 liegt als BGRA im Speicher
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, im.width, im.height)    # eigener Speicher: create_for_data stürzt ab,
        assert surf.get_stride() == im.width * 4                                 # wenn die Aufnahme den Puffer überlebt
        surf.get_data()[:] = raw; surf.mark_dirty()
        if jpeg:    # nur für die PDF: bettet das JPEG direkt ein (klein); write_pdf räumt danach auf
            surf.set_mime_data("image/jpeg", jpg)
        pw = side.w; ph = pw * 4 / 3

        def draw_photo(cr, x, y, surf=surf, pw=pw, ph=ph, iw=im.width):
            cr.save(); cr.translate(x, y); s = pw / iw; cr.scale(s, s)
            cr.set_source_surface(surf, 0, 0); cr.paint(); cr.restore()
        side.block(ph + 18, draw_photo)

    for sec in sections:
        col = side if (sec.get("side") and has_side) else main
        blocks = _section_blocks(doc, doc.page(0), sec, col.w, col is side)
        for i, (h, d) in enumerate(blocks):
            keep = blocks[1][0] if i == 0 and len(blocks) > 1 else 0
            col.block(h, d, keep)
        if blocks:
            col.y += 13
    if data.get("sign", True):
        ort = ", ".join(x for x in ((data.get("ort") or "").strip(), today_de()) if x)
        ol = doc.layout(cr, ort, SANS, 9, main_w / 2)
        ul = doc.layout(cr, "Unterschrift", SANS, 7.5, 140, LIGHT)

        def draw_sign(cr, x, y):
            yb = y + 26
            doc.show(cr, ol, x, yb - doc.h(ol))
            lx = x + max(doc.h(ol) and ol.get_pixel_extents()[1].width + 30, 150)
            cr.set_source_rgb(*GREY); cr.set_line_width(0.6); cr.move_to(lx, yb); cr.line_to(lx + 140, yb); cr.stroke()
            doc.show(cr, ul, lx, yb + 2)
        main.y += 6
        main.block(40, draw_sign)

    # Folgeseiten: weißer Grund, graue Spalte nur wo die Seitenspalte weiterläuft
    for n in range(1, len(doc.pages)):
        c = cairo.Context(doc.pages[n])
        c.set_operator(cairo.OPERATOR_DEST_OVER)
        if has_side and side.n >= n:
            c.set_source_rgb(*SIDE_BG); c.rectangle(SIDE_X, M_TOP - SIDE_PAD, SIDE_W, H - M_TOP - M_BOT + SIDE_PAD + 12); c.fill()
        c.set_source_rgb(1, 1, 1); c.paint()
    return doc.pages


def write_pdf(data, path):
    pages = render(data, jpeg=True)
    tmp = path + ".part"
    s = cairo.PDFSurface(tmp, W, H)
    s.set_metadata(cairo.PDFMetadata.TITLE, ("Lebenslauf " + (data.get("name") or "")).strip())
    s.set_metadata(cairo.PDFMetadata.AUTHOR, data.get("name") or "")
    s.set_metadata(cairo.PDFMetadata.CREATOR, "")
    cr = cairo.Context(s)
    for p in pages:
        cr.set_source_surface(p, 0, 0); cr.paint(); cr.show_page()
    s.finish()
    # Flächen freigeben, solange Python läuft: sonst ruft cairo das Aufräumen der JPEG-Daten erst beim
    # Beenden auf und Python stürzt ab
    del pages, cr, s
    import gc; gc.collect()
    os.replace(tmp, path)


def page_texture(page, width_px):
    sc = width_px / W
    img = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W * sc), int(H * sc))
    cr = cairo.Context(img)
    cr.set_source_rgb(1, 1, 1); cr.paint()
    cr.scale(sc, sc); cr.set_source_surface(page, 0, 0); cr.paint()
    buf = io.BytesIO(); img.write_to_png(buf)
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(buf.getvalue()))


# ---------- Seite ----------

class CvPage(tools.ToolPage):
    title = "Lebenslauf"

    def build(self):
        self.data = load()
        self._timer = 0
        self._crop_dirty = False
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
        self.box.set_vexpand(True)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, vexpand=True, hexpand=True,
                          shrink_start_child=False, shrink_end_child=False, wide_handle=True)
        self.box.append(paned)

        left = self.form_sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, width_request=380)
        self.form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_end=8)
        left.set_child(self.form)
        paned.set_start_child(left)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, width_request=300, margin_start=8)
        bar = Gtk.Box(spacing=8)
        bar.append(self.button("󰈦 als PDF speichern", self.export, "PDF wählen und speichern"))
        self.open_btn = self.button("󰏫 in scourge-pdf öffnen", self.open_pdf, small=True)
        self.open_btn.set_visible(False)
        bar.append(self.open_btn)
        self.info = Gtk.Label(xalign=1, hexpand=True); self.info.add_css_class("dim")
        bar.append(self.info)
        right.append(bar)
        zbar = Gtk.Box(spacing=4)
        zbar.append(self.button("−", lambda: self.set_zoom(self.zoom / 1.25), "Verkleinern (Strg+Mausrad)", small=True))
        self.zoom_lbl = Gtk.Button(label="100 %", tooltip_text="Auf Breite einpassen")
        self.zoom_lbl.add_css_class("pb"); self.zoom_lbl.add_css_class("small")
        self.zoom_lbl.connect("clicked", lambda *_: self.set_zoom(1.0))
        zbar.append(self.zoom_lbl)
        zbar.append(self.button("+", lambda: self.set_zoom(self.zoom * 1.25), "Vergrößern (Strg+Mausrad)", small=True))
        zbar.append(Gtk.Box(hexpand=True))
        zbar.append(self.button("󰆓 stand speichern", self.save_state, "Zwischenstand als Datei sichern (mit Foto)", small=True))
        zbar.append(self.button("󰝰 stand öffnen", self.open_state, "Gesicherten Zwischenstand laden", small=True))
        right.append(zbar)
        sw = self.prev_sw = Gtk.ScrolledWindow(vexpand=True)
        self.zoom = 1.0
        zs = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        zs.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def on_scroll(c, _dx, dy):
            if not c.get_current_event_state() & Gdk.ModifierType.CONTROL_MASK:
                return False
            self.set_zoom(self.zoom * (0.9 if dy > 0 else 1.1))
            return True
        zs.connect("scroll", on_scroll)
        sw.add_controller(zs)
        pinch = Gtk.GestureZoom()
        pinch.connect("begin", lambda *_: setattr(self, "_z0", self.zoom))
        pinch.connect("scale-changed", lambda _g, f: self.set_zoom(self._z0 * f))
        sw.add_controller(pinch)
        self.pages_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=4, margin_bottom=12,
                                 margin_start=4, margin_end=4)
        sw.set_child(self.pages_box)
        right.append(sw)
        paned.set_end_child(right)
        paned.set_position(470)
        self.last_pdf = self.last_state = None
        self._ztimer = 0
        self.rebuild()

    # --- Formular ---
    def changed(self, *_):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(350, self._apply)

    def _apply(self):
        self._timer = 0
        if self._crop_dirty:
            self._crop_dirty = False
            try:
                make_photo(self.data["photo_crop"])
            except OSError as e:
                self.tab.notify(f"Foto nicht gespeichert: {e}")
        try:
            save(self.data)
        except OSError as e:
            self.tab.notify(f"Lebenslauf nicht gespeichert: {e}")
        self.preview()
        return False

    def field(self, obj, key, placeholder, multi=False, rows=3):
        if multi:
            tv = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=8, right_margin=8,
                              accepts_tab=False, hexpand=True)
            tv.add_css_class("pb")
            tv.set_size_request(-1, rows * 20)
            buf = tv.get_buffer(); buf.set_text(obj.get(key, ""))
            tv.set_tooltip_text(placeholder)

            def upd(b):
                obj[key] = b.get_text(b.get_start_iter(), b.get_end_iter(), False); self.changed()
            buf.connect("changed", upd)
            lbl = Gtk.Label(label=placeholder, xalign=0); lbl.add_css_class("dim")
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.append(lbl); box.append(tv)
            return box
        e = Gtk.Entry(placeholder_text=placeholder, text=obj.get(key, ""), hexpand=True)
        e.add_css_class("pb")

        def upd(w):
            obj[key] = w.get_text(); self.changed()
        e.connect("changed", upd)
        return e

    def small(self, label, tip, cb):
        b = Gtk.Button(label=label, tooltip_text=tip, valign=Gtk.Align.START)
        b.add_css_class("pb"); b.add_css_class("small")
        b.connect("clicked", lambda *_: cb())
        return b

    def move(self, lst, i, d):
        j = i + d
        if 0 <= j < len(lst):
            lst[i], lst[j] = lst[j], lst[i]
            self.rebuild()

    def remove(self, lst, i):
        del lst[i]
        self.rebuild()

    def rebuild(self):
        adj = self.form_sw.get_vadjustment()
        pos = adj.get_value()
        # Leeren + Neuaufbau setzt die Scrollposition zurück (Fokus springt aufs erste Feld) -> danach wiederherstellen
        self.form_sw.get_root() and self.form_sw.get_root().set_focus(None)
        GLib.idle_add(lambda: adj.set_value(min(pos, adj.get_upper() - adj.get_page_size())) and False)
        while (c := self.form.get_first_child()):
            self.form.remove(c)
        d = self.data

        c = self.card("person", self.form)
        c.append(self.field(d, "name", "Vor- und Nachname"))
        c.append(self.field(d, "sub", "Beruf, Studium oder angestrebte Stelle"))
        c.append(self.field(d, "contact", "Kontakt (eine Angabe pro Zeile: Adresse, Telefon, E-Mail …)", multi=True, rows=4))
        prow = Gtk.Box(spacing=8)
        if d.get("photo") and os.path.exists(PHOTO):
            if os.path.exists(PHOTO_SRC):
                prow.append(self.cropper())
            else:           # Foto von vor 2.50: kein Original zum Verschieben da
                pic = Gtk.Picture.new_for_filename(PHOTO)
                pic.set_size_request(48, 64); pic.set_can_shrink(True); pic.add_css_class("cv-photo")
                prow.append(pic)
            btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            btns.append(self.small("󰋩 anderes foto", "Neues Foto wählen (wird auf 3:4 zugeschnitten)", self.pick_photo))
            btns.append(self.small("✕ foto entfernen", "Lebenslauf ohne Foto", self.drop_photo))
            prow.append(btns)
        else:
            prow.append(self.small("󰋩 foto hinzufügen", "Bild wählen – wird mittig auf 3:4 zugeschnitten", self.pick_photo))
        c.append(prow)
        srow = Gtk.Box(spacing=8)
        sw = Gtk.Switch(active=d.get("sign", True), valign=Gtk.Align.CENTER)
        srow.append(sw)
        srow.append(Gtk.Label(label="Ort, Datum und Unterschriftszeile", xalign=0))
        ort = self.field(d, "ort", "Ort, z. B. Dresden")
        ort.set_sensitive(sw.get_active())

        def on_sign(s, _p):
            d["sign"] = s.get_active(); ort.set_sensitive(s.get_active()); self.changed()
        sw.connect("notify::active", on_sign)
        c.append(srow)
        c.append(ort)

        secs = d["sections"]
        for i, sec in enumerate(secs):
            self.form.append(self.section_card(secs, i, sec))

        add = Gtk.Box(spacing=8)
        add.append(Gtk.Label(label="abschnitt hinzufügen:", xalign=0))
        for kind, name in KINDS.items():
            add.append(self.small("+ " + name, {"entries": "Zeitraum, Titel, Ort und Stichpunkte – z. B. Praktika",
                                                "text": "Ein freier Absatz – z. B. Profil",
                                                "pairs": "Etikett und Wert – z. B. Sprachen oder Kenntnisse"}[kind],
                                  lambda k=kind: self.add_section(k)))
        self.form.append(add)
        self.changed()

    def section_card(self, secs, i, sec):
        c = ch.Card(sec.get("title") or KINDS[sec["kind"]], spacing=8)
        head = Gtk.Box(spacing=6)
        t = self.field(sec, "title", "Überschrift")
        t.connect("changed", lambda w: c.set_title(w.get_text() or KINDS[sec["kind"]]))
        head.append(t)
        col = Gtk.DropDown.new_from_strings(["hauptspalte", "seitenspalte"])
        col.set_selected(1 if sec.get("side") else 0)
        col.set_tooltip_text("Hauptspalte links oder graue Spalte rechts")
        col.connect("notify::selected", lambda w, _p: (sec.__setitem__("side", w.get_selected() == 1), self.changed()))
        head.append(col)
        head.append(self.small("↑", "Abschnitt nach oben", lambda: self.move(secs, i, -1)))
        head.append(self.small("↓", "Abschnitt nach unten", lambda: self.move(secs, i, 1)))
        head.append(self.small("✕", "Abschnitt löschen", lambda: self.remove(secs, i)))
        c.append(head)

        kind = sec["kind"]
        if kind == "text":
            c.append(self.field(sec, "text", "Text", multi=True, rows=3))
            return c
        items = sec.setdefault("items", [])
        for j, it in enumerate(items):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            row = Gtk.Box(spacing=6)
            if kind == "entries":
                w = self.field(it, "when", "Zeitraum, z. B. 04/2025 – heute"); w.set_hexpand(False); w.set_width_chars(16)
                row.append(w); row.append(self.field(it, "what", "Titel / Position"))
            else:
                k = self.field(it, "k", "Etikett, z. B. Englisch"); k.set_hexpand(False); k.set_width_chars(14)
                row.append(k); row.append(self.field(it, "v", "Wert, z. B. C1"))
            row.append(self.small("↑", "Nach oben", lambda j=j: self.move(items, j, -1)))
            row.append(self.small("✕", "Eintrag löschen", lambda j=j: self.remove(items, j)))
            box.append(row)
            if kind == "entries":
                box.append(self.field(it, "org", "Firma / Hochschule, Ort"))
                box.append(self.field(it, "pts", "Stichpunkte (einer pro Zeile)", multi=True, rows=2))
                if j < len(items) - 1:
                    box.append(Gtk.Separator(margin_top=4))
            c.append(box)
        new = {"entries": lambda: {"when": "", "what": "", "org": "", "pts": ""}, "pairs": lambda: {"k": "", "v": ""}}[kind]
        more = self.small("+ " + ("station" if kind == "entries" else "zeile"), "Eintrag hinzufügen",
                          lambda: (items.append(new()), self.rebuild()))
        more.set_halign(Gtk.Align.START)
        c.append(more)
        return c

    def add_section(self, kind):
        sec = {"title": {"entries": "Stationen", "text": "Text", "pairs": "Liste"}[kind], "kind": kind,
               "side": kind == "pairs"}
        if kind == "text":
            sec["text"] = ""
        else:
            sec["items"] = [{"when": "", "what": "", "org": "", "pts": ""} if kind == "entries" else {"k": "", "v": ""}]
        self.data["sections"].append(sec)
        self.rebuild()

    # --- Foto ---
    def pick_photo(self):
        f = Gtk.FileFilter(name="Bilder")
        for e in ("jpg", "jpeg", "png", "webp", "heic", "avif", "tif", "tiff"):
            f.add_suffix(e)
        filters = Gio.ListStore.new(Gtk.FileFilter); filters.append(f)
        dlg = Gtk.FileDialog(title="Foto wählen", filters=filters)

        def done(dl, res):
            try:
                path = dl.open_finish(res).get_path()
            except GLib.Error:
                return
            try:
                set_photo(path)
            except Exception as e:
                self.tab.notify(f"Foto lässt sich nicht öffnen: {e}")
                return
            self.data["photo"] = True
            self.data["photo_crop"] = list(CROP0)
            self.rebuild()
        dlg.open(self.tab.win, None, done)

    def cropper(self):
        """Fotoausschnitt: ziehen verschiebt, Mausrad oder Regler zoomt."""
        from PIL import Image
        im = Image.open(PHOTO_SRC).convert("RGBA")
        im.thumbnail((800, 800))
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, im.width, im.height)
        surf.get_data()[:] = im.tobytes("raw", "BGRA"); surf.mark_dirty()
        ow, oh = im.width, im.height
        crop = self.data.setdefault("photo_crop", list(CROP0))
        PW, PH = 120, 160

        area = Gtk.DrawingArea(content_width=PW, content_height=PH, valign=Gtk.Align.START)
        area.add_css_class("cv-photo")
        area.set_cursor(Gdk.Cursor.new_from_name("grab"))
        area.set_tooltip_text("Ziehen verschiebt den Ausschnitt, Mausrad zoomt")

        def draw(_a, cr, w, h):
            x, y, bw, bh = crop_box(ow, oh, *crop)
            s = w / bw
            cr.scale(s, s); cr.translate(-x, -y)
            cr.set_source_surface(surf, 0, 0); cr.get_source().set_filter(cairo.FILTER_GOOD); cr.paint()
        area.set_draw_func(draw)

        def commit():
            self._crop_dirty = True
            area.queue_draw(); self.changed()

        start = {}
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", lambda *_: start.update(c=list(crop)))

        def upd(_g, dx, dy):
            _x, _y, bw, bh = crop_box(ow, oh, *crop)
            s = PW / bw
            # Bild folgt der Maus: nach rechts ziehen = Ausschnitt nach links; Mitte im erlaubten Bereich halten
            crop[0] = start["c"][0] - dx / s / ow
            crop[1] = start["c"][1] - dy / s / oh
            x, y, bw, bh = crop_box(ow, oh, *crop)
            crop[0], crop[1] = (x + bw / 2) / ow, (y + bh / 2) / oh
            commit()
        drag.connect("drag-update", upd)
        area.add_controller(drag)

        zoom = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 4, 0.05)
        zoom.set_value(crop[2]); zoom.set_draw_value(False); zoom.set_size_request(PW, -1)
        zoom.set_tooltip_text("Zoom")

        def on_zoom(sc):
            crop[2] = sc.get_value()
            x, y, bw, bh = crop_box(ow, oh, *crop)
            crop[0], crop[1] = (x + bw / 2) / ow, (y + bh / 2) / oh
            commit()
        zoom.connect("value-changed", on_zoom)
        scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll", lambda _c, _dx, dy: (zoom.set_value(zoom.get_value() * (0.93 if dy > 0 else 1.07)), True)[1])
        area.add_controller(scroll)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.append(area); box.append(zoom)
        return box

    def drop_photo(self):
        self.data["photo"] = False
        self.rebuild()

    # --- Vorschau / Export ---
    def preview(self):
        try:
            pages = render(self.data)
        except Exception as e:
            self.info.set_label(f"Fehler: {e}")
            return
        fit = max(260, self.prev_sw.get_width() - 8 if self.prev_sw.get_width() > 0 else 420)
        width = fit * self.zoom
        pics = []
        c = self.pages_box.get_first_child()
        while c:
            pics.append(c); c = c.get_next_sibling()
        for pic in pics[len(pages):]:
            self.pages_box.remove(pic)
        for i, p in enumerate(pages):
            if i < len(pics):
                pic = pics[i]
            else:
                pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, halign=Gtk.Align.CENTER)
                pic.add_css_class("cv-page")
                self.pages_box.append(pic)
            # shortcut: Textur auf 3000 px Breite gedeckelt, darüber wird nur noch hochskaliert
            pic.set_paintable(page_texture(p, min(width * 2, 3000)))
            if self.zoom == 1.0:        # einpassen: schrumpft mit dem Fenster mit
                pic.set_can_shrink(True); pic.set_size_request(-1, -1); pic.set_halign(Gtk.Align.FILL)
            else:
                pic.set_can_shrink(False); pic.set_size_request(int(width), int(width * H / W))
                pic.set_halign(Gtk.Align.CENTER)
        self.info.set_label(f"{len(pages)} Seite" + ("n" if len(pages) != 1 else ""))

    def set_zoom(self, z):
        z = max(0.3, min(4.0, z))
        if abs(z - 1.0) < 0.04:
            z = 1.0
        self.zoom = z
        self.zoom_lbl.set_label(f"{round(z * 100)} %")
        if self._ztimer:
            GLib.source_remove(self._ztimer)
        self._ztimer = GLib.timeout_add(60, lambda: setattr(self, "_ztimer", 0) or self.preview() or False)

    # --- Zwischenstände ---
    def _state_dialog(self, title):
        f = Gtk.FileFilter(name="Lebenslauf-Stand (*.json)"); f.add_suffix("json")
        filters = Gio.ListStore.new(Gtk.FileFilter); filters.append(f)
        dlg = Gtk.FileDialog(title=title, filters=filters)
        if self.last_state:
            dlg.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.last_state)))
        return dlg

    def save_state(self):
        name = (self.data.get("name") or "").strip().replace(" ", "-")
        dlg = self._state_dialog("Zwischenstand speichern")
        dlg.set_initial_name(f"Lebenslauf{'-' + name if name else ''}-{datetime.date.today():%Y-%m-%d}.json")

        def done(dl, res):
            try:
                path = dl.save_finish(res).get_path()
            except GLib.Error:
                return
            if not path.lower().endswith(".json"):
                path += ".json"
            try:
                with open(path + ".part", "w") as f:
                    json.dump(pack_state(self.data), f, ensure_ascii=False, indent=1)
                os.replace(path + ".part", path)
            except OSError as e:
                self.tab.notify(f"Stand nicht gespeichert: {e}")
                return
            self.last_state = path
            self.tab.notify("Stand gespeichert: " + os.path.basename(path))
        dlg.save(self.tab.win, None, done)

    def open_state(self):
        def done(dl, res):
            try:
                path = dl.open_finish(res).get_path()
            except GLib.Error:
                return
            try:
                with open(path) as f:
                    self.data = unpack_state(json.load(f))
            except (OSError, ValueError) as e:
                self.tab.notify(f"Stand lässt sich nicht öffnen: {e}")
                return
            self.last_state = path
            self.form_sw.get_vadjustment().set_value(0)     # neuer Stand: oben anfangen
            self.rebuild()
            self.tab.notify("Geöffnet: " + os.path.basename(path))
        self._state_dialog("Zwischenstand öffnen").open(self.tab.win, None, done)

    def export(self):
        name = (self.data.get("name") or "").strip().replace(" ", "-")
        dlg = Gtk.FileDialog(title="Lebenslauf speichern", initial_name=f"Lebenslauf{'-' + name if name else ''}.pdf")
        if self.last_pdf:
            dlg.set_initial_folder(Gio.File.new_for_path(os.path.dirname(self.last_pdf)))

        def done(dl, res):
            try:
                path = dl.save_finish(res).get_path()
            except GLib.Error:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            try:
                write_pdf(self.data, path)
            except Exception as e:
                self.tab.notify(f"PDF nicht gespeichert: {e}")
                return
            self.last_pdf = path
            self.open_btn.set_visible(True)
            self.tab.notify("Gespeichert: " + os.path.basename(path))
        dlg.save(self.tab.win, None, done)

    def open_pdf(self):
        if self.last_pdf and os.path.exists(self.last_pdf):
            import sys
            main = sys.modules.get("__main__")
            if hasattr(main, "open_in_pdf_editor"):
                main.open_in_pdf_editor(self.last_pdf)
            else:
                Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(self.last_pdf), None)


import chrome as ch  # noqa: E402  (nach tools, wie in den anderen Seiten)
