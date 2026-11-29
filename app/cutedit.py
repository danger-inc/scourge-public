# Bedienung des Video-Schnitts: Projektdateien (.scourge), Rechtsklick-Menüs, Übergänge direkt an der Schnittkante,
# Formen, Marker, Oberflächengröße und Anordnung. Wird als Mixin in cutter.CutterPage eingehängt.
import hashlib, json, math, os, re, threading, time

import cairo
from gi.repository import Gdk, Gio, GLib, Gtk

import cutter as ct      # gegenseitiger Import: ct.* erst zur Laufzeit benutzen

PROJECT_EXT = ".scourge"
PROJECT_DIR = os.path.expanduser("~/Videos/scourge-projekte")


# ---------- Formen: wie Texte ein durchsichtiges Bild in Projektgröße, Vorschau und Export nutzen dieselbe Datei
SHAPES = {   # Schlüssel → (Name, Symbol, Breite, Höhe als Anteil der kurzen Bildseite)
    "rect": ("Rechteck", chr(0xF0764), 0.5, 0.3), "round": ("Abgerundet", chr(0xF14FB), 0.5, 0.3),
    "ellipse": ("Kreis", chr(0xF0765), 0.35, 0.35), "triangle": ("Dreieck", chr(0xF0536), 0.35, 0.32),
    "line": ("Linie", chr(0xF0374), 0.6, 0.012), "arrow": ("Pfeil", chr(0xF0734), 0.5, 0.18),
    "star": ("Stern", chr(0xF04CE), 0.35, 0.35), "hexagon": ("Sechseck", chr(0xF02D8), 0.36, 0.32),
    "heart": ("Herz", chr(0xF02D1), 0.34, 0.32), "bubble": ("Sprechblase", chr(0xF0361), 0.5, 0.35),
}
SHAPE_DEFAULT = {"shape": "rect", "color": "#ffcc33", "fa": 1.0, "stroke": "#ffffff", "sw": 0.0, "w": 0.5, "h": 0.3,
                 "radius": 0.25, "shadow": 0.0}


def _shape_path(cr, kind, w, h, radius):
    """Umriss um (0, 0), w×h groß."""
    x0, y0, x1, y1 = -w / 2, -h / 2, w / 2, h / 2

    def poly(pts):
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        cr.close_path()

    def rounded(by1):
        r = max(0.01, min(w, by1 - y0) / 2 * radius * 2 if radius < 0.5 else min(w, by1 - y0) / 2)
        cr.new_sub_path()
        cr.arc(x1 - r, y0 + r, r, -math.pi / 2, 0)
        cr.arc(x1 - r, by1 - r, r, 0, math.pi / 2)
        if kind == "bubble":                              # Zipfel unten links
            cr.line_to(x0 + w * 0.42, by1); cr.line_to(x0 + w * 0.18, y1); cr.line_to(x0 + w * 0.22, by1)
        cr.arc(x0 + r, by1 - r, r, math.pi / 2, math.pi)
        cr.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()
    if kind == "ellipse":
        cr.save()
        cr.scale(max(w, 1e-3) / 2, max(h, 1e-3) / 2)
        cr.new_sub_path()
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
    elif kind == "round":
        rounded(y1)
    elif kind == "bubble":
        rounded(y0 + h * 0.78)
    elif kind == "triangle":
        poly([(0, y0), (x1, y1), (x0, y1)])
    elif kind == "arrow":
        head = min(w * 0.6, h)
        poly([(x0, -h / 5), (x1 - head, -h / 5), (x1 - head, y0), (x1, 0), (x1 - head, y1), (x1 - head, h / 5), (x0, h / 5)])
    elif kind == "star":
        poly([((w / 2 if i % 2 == 0 else w * 0.19) * math.sin(i * math.pi / 5),
               -(h / 2 if i % 2 == 0 else h * 0.19) * math.cos(i * math.pi / 5)) for i in range(10)])
    elif kind == "hexagon":
        poly([(x0 + w * 0.25, y0), (x1 - w * 0.25, y0), (x1, 0), (x1 - w * 0.25, y1), (x0 + w * 0.25, y1), (x0, 0)])
    elif kind == "heart":
        cr.move_to(0, y1)
        cr.curve_to(x0 * 0.6, y0 + h * 0.75, x0, y0 + h * 0.55, x0, y0 + h * 0.3)
        cr.curve_to(x0, y0 - h * 0.1, -w * 0.06, y0 - h * 0.06, 0, y0 + h * 0.24)
        cr.curve_to(w * 0.06, y0 - h * 0.06, x1, y0 - h * 0.1, x1, y0 + h * 0.3)
        cr.curve_to(x1, y0 + h * 0.55, x1 * 0.6, y0 + h * 0.75, 0, y1)
        cr.close_path()
    else:
        cr.rectangle(x0, y0, w, h)


def render_shape(spec, W, H):
    """Form → PNG (W×H, durchsichtig, Form in der Mitte); liefert wie render_text (Pfad, belegter Breitenanteil)."""
    from PIL import Image, ImageFilter
    sp = SHAPE_DEFAULT | spec
    key = hashlib.md5(json.dumps(["form", sp, W, H], sort_keys=True).encode()).hexdigest()[:16]
    out = os.path.join(ct.TEXT_DIR, key + ".png")
    m = min(W, H)
    w, h, sw = max(1.0, sp["w"] * m), max(1.0, sp["h"] * m), sp["sw"] * m
    half = (w + sw) / 2 / W
    span = (max(0.0, 0.5 - half), min(1.0, 0.5 + half))
    if os.path.exists(out):
        return out, span

    def rgb(x):
        return tuple(int(x.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    cr.translate(W / 2, H / 2)
    _shape_path(cr, sp["shape"], w, h, sp["radius"])
    cr.set_source_rgba(*rgb(sp["color"]), sp["fa"])
    if sw > 0.3:
        cr.fill_preserve()
        cr.set_source_rgb(*rgb(sp["stroke"]))
        cr.set_line_width(sw)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
    else:
        cr.fill()
    surf.flush()
    img = Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRa", surf.get_stride(), 1)
    if sp["shadow"] > 0.01:
        a = img.getchannel("A").filter(ImageFilter.GaussianBlur(m * 0.012)).point(lambda v: int(v * sp["shadow"] * 0.85))
        off = Image.new("L", (W, H), 0)
        off.paste(a, (0, int(m * 0.008)))
        blk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        blk.putalpha(off)
        img = Image.alpha_composite(blk, img)
    os.makedirs(ct.TEXT_DIR, exist_ok=True)
    img.save(out + ".part.png")
    os.replace(out + ".part.png", out)
    return out, span


# ---------- Oberflächengröße: alle px-Maße der App-Stile noch einmal, skaliert, nur innerhalb von .cut-page
_SCALE_PROPS = re.compile(r"^(font-size|padding(-\w+)?|margin(-\w+)?|min-(width|height)|border-radius|border-spacing|-gtk-icon-size)$")


def scaled_css(css, k):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = [f".cut-page {{ font-size: {k * 100:.0f}%; }}"]
    for head, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel = head.rsplit(";", 1)[-1].strip()             # davor stehen evtl. @define-color-Zeilen
        if not sel or sel.startswith("@") or re.match(r"^(from|to|[\d.]+%)", sel):
            continue
        decl = []
        for d in body.split(";"):
            prop, _, val = d.partition(":")
            if _SCALE_PROPS.match(prop.strip()) and re.search(r"\d(px|em)?\b", val) and "px" in val:
                decl.append(f"{prop.strip()}: " + re.sub(r"(\d+(?:\.\d+)?)px", lambda m: f"{float(m[1]) * k:.2f}px", val.strip()))
        if decl:
            sels = re.split(r",(?![^()]*\))", sel)
            out.append(", ".join(".cut-page " + s.strip() for s in sels) + " { " + "; ".join(decl) + "; }")
    return "\n".join(out)


_scale_provider = None


def apply_scale_css(css, k):
    global _scale_provider
    if _scale_provider is None:
        _scale_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), _scale_provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER + 20)
    _scale_provider.load_from_string("" if abs(k - 1) < 0.005 else scaled_css(css, k))


def audio_peaks(path):
    """Lautstärke-Verlauf (Spitze und Effektivwert, 100 Werte je Sekunde) als numpy-Felder 0…1, stückweise gelesen."""
    import numpy as np
    import subprocess
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    peak, rms = [], []
    while True:
        raw = p.stdout.read(160 * 2 * 4096)
        n = len(raw) // 320
        if n:
            a = np.frombuffer(raw[:n * 320], dtype="<i2").astype("f4").reshape(n, 160) / 32768.0
            peak.append(np.abs(a).max(1))
            rms.append(np.sqrt((a * a).mean(1)))
        if len(raw) < 160 * 2 * 4096:
            break
    p.stdout.close()
    p.wait()
    return (np.concatenate(peak), np.concatenate(rms)) if peak else None


def project_error(data):
    """Ist das eine brauchbare Projektdatei? Liefert eine Fehlermeldung oder None (die Datei kann von überall kommen)."""
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list) or not isinstance(data.get("items"), list):
        return "Das ist keine scourge-Projektdatei."
    try:
        for p in data["sources"]:
            if not isinstance(p, str):
                return "Die Projektdatei ist beschädigt."
        for i in data["items"]:
            i["src"], i["lane"] = int(i["src"]), max(0, min(ct.MAX_LANES - 1, int(i["lane"])))
            if "alane" in i:
                i["alane"] = max(0, min(ct.MAX_LANES - 1, int(i["alane"])))
            for k in ("s", "e", "pos"):
                i[k] = float(i[k])
            if not 0 <= i["src"] < len(data["sources"]) or not i["e"] > i["s"] >= 0 or i["pos"] < 0:
                return "Die Projektdatei ist beschädigt."
            if i.get("cc"):                               # landet unformatiert im ffmpeg-Filter
                i["cc"] = {k: [float(v) for v in i["cc"][k]] for k in ("g", "o")}
        if data.get("tracks"):
            data["tracks"] = [max(1, min(ct.MAX_LANES - 1, int(n))) for n in data["tracks"]]
            if len(data["tracks"]) != 2:
                return "Die Projektdatei ist beschädigt."
        data["flags"] = ["".join(c for c in "msl" if c in str(f)) for f in data.get("flags") or []][:ct.MAX_LANES]
        for m in data.get("markers") or []:
            m["t"], m["id"], m["name"] = float(m["t"]), int(m["id"]), str(m.get("name", ""))
    except (KeyError, TypeError, ValueError):
        return "Die Projektdatei ist beschädigt."
    return None


def find_media(data, base, extra=None):
    """Pfade der Medien: wie gespeichert, sonst neben der Projektdatei, sonst im gewählten Ordner (None = fehlt)."""
    found = {}
    if extra:
        for root, dirs, names in os.walk(extra):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for n in names:
                found.setdefault(n, os.path.join(root, n))
    rel = data.get("rel") or []
    out = []
    for n, p in enumerate(data["sources"]):
        name = os.path.basename(p)
        cands = [p] + ([os.path.join(base, rel[n])] if n < len(rel) and isinstance(rel[n], str) else []) + \
                [os.path.join(base, name)] + ([found[name]] if name in found else [])
        out.append(next((os.path.normpath(c) for c in cands if os.path.isfile(c)), None))
    return out


class EditMixin:
    # ================= Projektdateien =================
    def save_project(self, then=None):
        """Strg+S: in die Projektdatei schreiben; gibt es noch keine, fragen, wohin."""
        if not self.sources:
            return self.tab.notify("Noch nichts zu speichern – erst Medien hinzufügen.")
        if not self.project_file:
            return self.save_project_as(then)
        if self.write_project(self.project_file) and then:
            then()

    def save_project_as(self, then=None):
        if not self.sources:
            return self.tab.notify("Noch nichts zu speichern – erst Medien hinzufügen.")
        self.pause()
        folder = os.path.dirname(self.project_file) if self.project_file else PROJECT_DIR
        os.makedirs(folder, exist_ok=True)
        stem = os.path.splitext(os.path.basename(self.project_file or self.path))[0]
        dlg = Gtk.FileDialog(title="Projekt speichern", initial_name=stem + PROJECT_EXT,
                             initial_folder=Gio.File.new_for_path(folder))

        def done(d, res):
            try:
                out = d.save_finish(res).get_path()
            except GLib.Error:
                return
            if not out:
                return
            if not out.lower().endswith(PROJECT_EXT):
                out += PROJECT_EXT
                if os.path.exists(out):                    # die Endung kam erst jetzt dazu: nicht still überschreiben
                    return self.tab.notify(f"„{os.path.basename(out)}“ gibt es schon – bitte anderen Namen wählen.")
            if self.write_project(out) and then:
                then()
        dlg.save(self.tab.win, None, done)

    def write_project(self, path):
        base = os.path.dirname(path)
        data = self.project_dict() | {"scourge": 1, "rel": [os.path.relpath(c["path"], base) for c in self.sources]}
        tmp = path + ".part"
        try:
            with open(tmp, "w") as f:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
        except OSError as e:
            self.tab.notify(f"Projekt ließ sich nicht speichern: {e.strerror}")
            return False
        self.project_file = path
        self.dirty = False
        self._remember_project(path)
        self.draft_card.set_visible(False)
        self.afterload_title()
        self.tab.notify(f"Projekt „{os.path.basename(path)}“ gespeichert.")
        return True

    def _remember_project(self, path):
        import settings_menu
        settings_menu.put("cutter_projects", [path] + [p for p in self.recent_projects() if p != path][:7])
        self.tab.app_main.add_recent(path)

    def recent_projects(self):
        import settings_menu
        return [p for p in (settings_menu.get("cutter_projects") or []) if isinstance(p, str) and os.path.exists(p)]

    def pick_project(self):
        self.pause()
        dlg = Gtk.FileDialog(title="Projekt öffnen")
        f = Gtk.FileFilter(name="scourge-Projekte")
        f.add_pattern("*" + PROJECT_EXT)
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        if os.path.isdir(PROJECT_DIR):
            dlg.set_initial_folder(Gio.File.new_for_path(PROJECT_DIR))

        def done(d, res):
            try:
                path = d.open_finish(res).get_path()
            except GLib.Error:
                return
            if path:
                self.tab.open_cutter(path)                # fragt vorher nach ungesicherten Änderungen
        dlg.open(self.tab.win, None, done)

    def load_project(self, path, extra=None):
        try:
            with open(path) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return self.tab.notify("Projekt ließ sich nicht lesen.")
        err = project_error(data)
        if err:
            return self.tab.notify(err)
        base = os.path.dirname(path)
        paths = find_media(data, base, extra)
        der = data.get("derived") or {}
        gone = [data["sources"][n] for n, p in enumerate(paths) if p is None and not (der.get(str(n)) or {}).get("text")]
        if not gone:
            return self._open_data(data, paths, path)
        names = "\n".join("• " + os.path.basename(p) for p in gone[:8]) + ("\n…" if len(gone) > 8 else "")
        dlg = Gtk.AlertDialog(message=f"{len(gone)} Datei(en) des Projekts fehlen",
                              detail=names + "\n\nVerschoben? Dann den Ordner wählen, in dem sie jetzt liegen. "
                                     "„Ohne sie öffnen“ lässt ihre Stücke weg, die Projektdatei bleibt unverändert.",
                              buttons=["Abbrechen", "Ohne sie öffnen", "Ordner suchen …"], cancel_button=0, default_button=2)

        def done(d, res):
            try:
                i = d.choose_finish(res)
            except GLib.Error:
                return
            if i == 1:
                self._open_data(data, paths, None)        # ohne Projektdatei: Speichern fragt nach einem neuen Namen
            elif i == 2:
                fd = Gtk.FileDialog(title="Ordner mit den Medien")

                def picked(d2, res2):
                    try:
                        folder = d2.select_folder_finish(res2).get_path()
                    except GLib.Error:
                        return
                    self.load_project(path, folder)
                fd.select_folder(self.tab.win, None, picked)
        dlg.choose(self.tab.win, None, done)

    def _open_data(self, data, paths, project):
        self.load_data(data, paths)
        self.project_file = project
        self.find_drafts()
        if project:
            self._remember_project(project)
        self.afterload_title()
        self.tab.notify(f"Projekt „{os.path.basename(project)}“ geöffnet." if project else
                        "Projekt ohne die fehlenden Dateien geöffnet.")

    def load_data(self, data, paths):
        """Gespeicherten Schnitt herstellen. paths = Pfad je Quelle (None: fehlt, ihre Stücke entfallen)."""
        self.stop()
        self.shutdown()
        self.load_token += 1
        self.sources, self.items, self.sel, self.undo_stack, self.redo_stack = [], [], None, [], []
        self.markers, self.picked, self.mark_sel = [dict(m) for m in data.get("markers") or []], set(), None
        self.cover_t = data.get("cover"); self.sync_cover()
        if data.get("subs"):
            self.subs = data["subs"]
            self.refresh_subs()
        self.refresh_history(); self.refresh_markers()
        self.cur_src, self._driving = None, {}
        if data.get("proj"):
            self.proj = ct.PROJ_DEFAULT | {k: v for k, v in data["proj"].items() if k in ct.PROJ_DEFAULT}
        new = {}                                          # alte → neue Quellen-Nummer
        for n, p in enumerate(paths):
            extra = (data.get("derived") or {}).get(str(n)) or {}
            if extra.get("text"):                         # Texte/Formen werden neu gerendert, der Cache darf weg sein
                spec = next((i["txt"] for i in data["items"] if i["src"] == n and i.get("txt")), None)
                if spec:
                    new[n] = self.text_source(spec)
                continue
            c = self.probe_any(p) if p else None
            if c is None:
                continue
            c.update({k: v for k, v in extra.items() if v})
            self.setup_play(c, self.load_token)
            new[n] = len(self.sources)
            self.sources.append(c)
        for i in data["items"]:
            if i["src"] in new:
                it = self.new_item(new[i["src"]], i["s"], i["e"], i["pos"], i["lane"])
                for k in ct.ITEM_KEYS:
                    if k in i:
                        it[k] = i[k]
        self.tracks = list(data.get("tracks") or [1, 1])
        self.flags = list(data.get("flags") or []) if data.get("tracks") else []
        self.fix_lanes(compact=not data.get("tracks"))    # ältere Projekte: Bild und Ton auf eigene Spuren
        self._next_grp = max([i.get("grp", 0) for i in self.items] + [0]) + 1
        if data.get("grade"):
            self.set_look(ct.grade.look(data["grade"]))
        self.dirty = False
        self.afterload(False)
        self.zoom_fit()
        token = self.load_token
        for c in self.sources:
            if not c.get("text"):
                threading.Thread(target=self.make_strips, args=(c, token), daemon=True).start()
        self.dirty = False
        self.seek(float(data.get("playhead") or 0))
        self.draft_card.set_visible(False)

    def afterload_title(self):
        if self.project_file:
            self.title = "Projekt: " + os.path.splitext(os.path.basename(self.project_file))[0]
            self.tab.set_title(self.title, self.subtitle)

    # ================= Anordnung und Größe der Oberfläche =================
    def set_tall(self, tall):
        """Die rechte untere Ecke gehört den Werkzeugen (tall) oder der Zeitleiste."""
        self.tall = tall
        lm = self.grid_root.get_layout_manager()
        for w in (self.bar, self.tl_handle, self.tl_frame):
            lm.get_layout_child(w).set_column_span(1 if tall else 2)
        lm.get_layout_child(self.insp).set_row_span(4 if tall else 1)
        self.insp.set_margin_bottom(16 if tall else 0)
        if self.tall_btn.get_active() != tall:
            self.tall_btn.set_active(tall)
        import settings_menu
        if bool(settings_menu.get("cutter_tall", False)) != tall:
            settings_menu.put("cutter_tall", tall)

    def set_ui_scale(self, k):
        self.ui_k = max(0.6, min(1.4, round(k, 2)))
        self.insp.set_size_request(int(330 * self.ui_k), -1)
        apply_scale_css(getattr(self.tab.app_main, "css_text", ""), self.ui_k)
        if hasattr(self, "ui_scale") and abs(self.ui_scale.get_value() - self.ui_k * 100) > 0.5:
            self.ui_scale.set_value(self.ui_k * 100)
        if self._ui_timer:
            GLib.source_remove(self._ui_timer)

        def store():
            self._ui_timer = None
            import settings_menu
            settings_menu.put("cutter_ui", self.ui_k)
            settings_menu.put("cutter_lane", self.lane_k)
            return False
        self._ui_timer = GLib.timeout_add(500, store)

    def set_lane_scale(self, k):
        self.lane_k = max(0.5, min(4.0, k))
        self.resize_timeline()
        self.ph_layer.queue_draw()
        self.set_ui_scale(self.ui_k)                      # merkt sich beides

    def build_view_popover(self):
        pop = Gtk.Popover()
        g = Gtk.Grid(column_spacing=10, row_spacing=4, margin_start=6, margin_end=6, margin_top=4, margin_bottom=4)
        self.ui_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 60, 140, 5)
        self.lane_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 50, 400, 10)
        for r, (name, sc, val, cb) in enumerate((
                ("Bedienelemente", self.ui_scale, self.ui_k * 100, lambda s: self._ui_slide(s.get_value() / 100)),
                ("Spurhöhe", self.lane_scale, self.lane_k * 100, lambda s: self.set_lane_scale(s.get_value() / 100)))):
            sc.set_value(val)
            sc.set_size_request(200, -1)
            sc.set_draw_value(True); sc.set_value_pos(Gtk.PositionType.RIGHT)
            sc.set_format_value_func(lambda s_, v: f"{v:.0f} %")
            sc.add_mark(100, Gtk.PositionType.BOTTOM, None)
            sc.add_css_class("pb")
            sc.connect("value-changed", cb)
            g.attach(Gtk.Label(label=name, xalign=0), 0, r, 1, 1)
            g.attach(sc, 1, r, 1, 1)
        g.attach(self.button("Zurücksetzen", lambda: (self.ui_scale.set_value(100), self.lane_scale.set_value(100)),
                             "Beides auf 100 %"), 1, 2, 1, 1)
        pop.set_child(g)
        return pop

    def _ui_slide(self, k):
        """Regler: erst nach kurzer Ruhe umstellen, sonst verrutscht er unter der Maus."""
        if getattr(self, "_ui_slide_t", None):
            GLib.source_remove(self._ui_slide_t)
        self._ui_slide_t = GLib.timeout_add(150, lambda: (setattr(self, "_ui_slide_t", None), self.set_ui_scale(k), False)[-1])

    # ================= Magnet für die Maus, Marker =================
    def snap_mouse(self, t, skip_marker=None, playhead=False):
        """Zeit unter dem Zeiger an nahe Kanten, Marker und Beats ziehen; liefert (t, Führungslinie-x oder None)."""
        if not self.magnet:
            return t, None
        lim = ct.SNAP_PX / max(1e-6, self._px_s())
        pts = [0.0] + [m["t"] for m in self.markers if m["id"] != skip_marker] + self.beat_times() + \
              [x for o in self.items for x in (o["pos"], o["pos"] + self.length(o))] + ([self.playhead] if playhead else [])
        p = min(pts, key=lambda x: abs(x - t))
        return (p, self.x_of(p)) if abs(p - t) < lim else (t, None)

    def cur_marker(self):
        return next((m for m in self.markers if m["id"] == self.mark_sel), None)

    def marker_at(self, x, y):
        if y - self._vy() > 15:
            return None
        hits = [m for m in self.markers if abs(self.x_of(m["t"]) - x) <= 8]
        return min(hits, key=lambda m: abs(self.x_of(m["t"]) - x), default=None)

    def select_marker(self, m):
        self.mark_sel = m["id"] if m else None
        if m:
            self.sel, self.picked = None, set()
        self.refresh_list()

    def delete_marker(self, m):
        if m is None:
            return
        self.save_undo("Marker entfernen")
        self.markers = [x for x in self.markers if x["id"] != m["id"]]
        self.mark_sel = None
        self._markers_changed()

    def move_marker(self, m, t, label="Marker verschieben"):
        self.save_undo(label)
        m["t"] = max(0.0, t)
        self._markers_changed()

    def _markers_changed(self):
        self.markers.sort(key=lambda m: m["t"])
        self.mark_dirty()
        self.refresh_markers()
        self.timeline.queue_draw()

    def add_marker(self, t):
        self.save_undo("Marker setzen")
        mid = max([m["id"] for m in self.markers] + [0]) + 1
        self.markers.append({"id": mid, "t": t, "name": f"Marker {mid}"})
        self.mark_sel = mid
        self._markers_changed()

    # ================= Aufklapper an der Zeitleiste =================
    def _popover(self, x, y, child, pos=Gtk.PositionType.TOP):
        old = getattr(self, "_tl_pop", None)
        if old:
            old.popdown()
        pop = Gtk.Popover(has_arrow=True, autohide=True, position=pos)
        pop.set_child(child)
        pop.set_parent(self.timeline)
        ha = self.tl_scroll.get_hadjustment()               # Kante außerhalb der Ansicht: am Rand zeigen
        x = max(ha.get_value() + 4, min(x, ha.get_value() + ha.get_page_size() - 4))
        y = max(self._vy() + ct.RULER, y)
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
        pop.set_pointing_to(r)

        def closed(p):
            if getattr(self, "_tl_pop", None) is p:
                self._tl_pop = None
            GLib.idle_add(lambda: (p.unparent(), False)[-1])
        pop.connect("closed", closed)
        self._tl_pop = pop
        pop.popup()
        return pop

    def _menu(self, x, y, rows):
        """Rechtsklick-Menü: None = Trennlinie, Widget = so einsetzen, sonst (Symbol, Text, Taste, Funktion)."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for row in rows:
            if row is None:
                if box.get_last_child() is not None and not isinstance(box.get_last_child(), Gtk.Separator):
                    box.append(Gtk.Separator(margin_top=3, margin_bottom=3))
                continue
            if isinstance(row, Gtk.Widget):
                box.append(row)
                continue
            icon, text, key, cb = row
            b = Gtk.Button()
            b.add_css_class("flat"); b.add_css_class("ctx-row")
            line = Gtk.Box(spacing=8)
            line.append(Gtk.Label(label=icon, width_chars=2))
            line.append(Gtk.Label(label=text, xalign=0, hexpand=True))
            if key:
                k = Gtk.Label(label=key)
                k.add_css_class("ctx-key")
                line.append(k)
            b.set_child(line)
            b.connect("clicked", lambda *_, cb=cb: (pop.popdown(), cb()))
            box.append(b)
        if isinstance(box.get_last_child(), Gtk.Separator):
            box.remove(box.get_last_child())
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                propagate_natural_width=True, max_content_height=640)
        sc.set_child(box)
        pop = self._popover(x, y, sc, Gtk.PositionType.RIGHT)
        return pop

    def on_context(self, g, _n, x, y):
        if not self.sources:
            return
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        self.stop()
        t = self.t_of(x)
        m = self.marker_at(x, y)
        if m:
            return self.marker_menu(m, x, y)
        it = self.item_hit(x, y)
        if it is None:
            ts, _ = self.snap_mouse(t, playhead=True)
            rows = [("󰐃", "Marker hier setzen", "B", lambda: self.add_marker(ts))]
            if y - self._vy() >= ct.RULER:
                lane = self.lane_at(y)
                rows = ([(ct.I["paste"], "Hier einfügen", "Strg+V", lambda: self.paste(at=ts, lane=lane))] if self.clipboard else []) + rows + [
                    (ct.I["ripple"], "Lücke schließen", "", lambda: self.close_gap_at(t, lane)),
                    None,
                    ("󰊄", "Text einfügen", "Umschalt+T", lambda: (self.seek(ts), self.add_text())),
                    ("󰠲", "Form einfügen …", "", lambda: (self.seek(ts), self.insp_btns["edit"].set_active(True),
                                                          self.shape_expand())),
                    (ct.I["add"], "Medien hinzufügen …", "Strg+I", self.pick_add)]
                used = self.used_lanes()
                if any(l not in used for lo, hi in (self.zone(True), self.zone(False)) if hi - lo > 1 for l in range(lo, hi)):
                    rows.append(("󰆴", "Leere Spuren entfernen", "", self.compact_lanes))
            rows += [None, (ct.I["fit"], "Alles zeigen", "Umschalt+Z", self.zoom_fit)]
            return self._menu(x, y, rows)
        if it is not self.sel and it["id"] not in self.picked:
            self.picked = set()
            self.mark_sel = None
            self.select(it)
        elif it is not self.sel:
            old = self.sel                                 # Mehrfachauswahl bleibt, das angeklickte führt
            self.picked = (self.picked - {it["id"]}) | ({old["id"]} if old else set())
            self.select(it)
        self.item_menu(it, t, x, y)

    def item_menu(self, it, t, x, y):
        ts, _ = self.snap(t, it)
        hv, ha = self.has_v(it), self.has_a(it)
        c = self.sources[it["src"]]
        video = c["has_video"] and not c.get("img")
        rows = [(ct.I["split"], "Hier teilen", "S", lambda: self.split_at(it["id"], ts)),
                (chr(0xF0793), "Anfang hier", "I", lambda: (self.seek(ts), self.trim_start())),
                (chr(0xF0794), "Ende hier", "O", lambda: (self.seek(ts), self.trim_end())),
                None,
                ("󰆐", "Ausschneiden", "Strg+X", self.cut_sel),
                (ct.I["copy"], "Kopieren", "Strg+C", self.copy_sel)]
        if self.clipboard:
            rows.append((ct.I["paste"], "Einfügen", "Strg+V", self.paste))
        rows += [(ct.I["dup"], "Duplizieren", "Strg+D", self.duplicate), None]
        if video and c["has_audio"]:
            if it.get("part"):
                rows.append(("󰌷", "Ton und Bild wieder verbinden", "", lambda: self.join_audio(it["id"])))
            else:
                rows.append(("󰌸", "Ton vom Bild trennen", "", lambda: self.detach_audio(it["id"])))
        if ha:
            rows.append((ct.I["vol" if it.get("mute") else "mute"], "Ton an" if it.get("mute") else "Stumm", "M",
                         lambda: (self._set_clip("mute", not it.get("mute", False)), self._sync_clip_ui())))
            vol = Gtk.Box(spacing=8)
            vol.add_css_class("ctx-vol")
            vol.append(Gtk.Label(label=ct.I["vol"], width_chars=2))
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 5)
            sc.set_value(100 * it.get("vol", 1.0))
            sc.set_hexpand(True); sc.set_draw_value(True); sc.set_value_pos(Gtk.PositionType.RIGHT)
            sc.set_format_value_func(lambda s_, v: f"{int(v)} %")
            sc.set_tooltip_text("Lautstärke des markierten Stücks")
            sc.add_css_class("pb")
            sc.connect("value-changed", lambda s: self._set_clip("vol", s.get_value() / 100))
            vol.append(sc)
            rows.append(vol)
        rows += [None,
                 ("◐", "Übergang am Anfang …", "", lambda: self.edge_popover(it["id"], "l")),
                 ("◑", "Übergang am Ende …", "", lambda: self.edge_popover(it["id"], "r")),
                 None]
        if len(self.members(it)) > 1 and not it.get("grp"):
            rows.append(("󰕪", "Gruppieren", "Strg+G", self.group_sel))
        if it.get("grp"):
            rows.append(("󰕫", "Gruppe lösen", "Strg+Umschalt+G", self.ungroup_sel))
        lo, hi = self.zone(self.has_v(it))
        more = self.lane_count() < ct.MAX_LANES
        if it["lane"] > lo or more:
            rows.append(("󰁝", "Eine Spur höher", "Alt+↑", lambda: self.move_lane(-1)))
        if it["lane"] < hi - 1 or more:
            rows.append(("󰁅", "Eine Spur tiefer", "Alt+↓", lambda: self.move_lane(1)))
        rows += [None]
        if hv:
            rows.append(("󰏫", "Bild bearbeiten", "3", lambda: self.insp_btns["clip"].set_active(True)))
        if ha:
            rows.append(("󰎈", "Ton bearbeiten", "4", lambda: self.insp_btns["ton"].set_active(True)))
        if not c.get("text"):
            rows.append((ct.I["folder"], "Datei im Ordner zeigen", "", lambda: Gtk.FileLauncher(
                file=Gio.File.new_for_path(c["path"])).open_containing_folder(self.tab.win, None, None)))
        rows += [None,
                 (ct.I["delete"], "Löschen", "Entf", self.delete_sel),
                 (ct.I["ripple"], "Entfernen und nachrücken", "Umschalt+Entf", self.remove_sel)]
        pop = self._menu(x, y, rows)
        pop.connect("closed", lambda *_: self._sync_clip_ui())

    def marker_menu(self, m, x, y):
        self.select_marker(m)
        e = Gtk.Entry(text=m["name"], margin_start=4, margin_end=4, margin_bottom=4)
        e.add_css_class("pb")
        mid = m["id"]

        def rename(*_):
            cur = next((k for k in self.markers if k["id"] == mid), None)
            if cur and e.get_text() != cur["name"]:
                self.save_undo("Marker umbenennen")
                cur["name"] = e.get_text()
                self._markers_changed()
        e.connect("activate", lambda *_: pop.popdown())
        pop = self._menu(x, y, [
            e, ("󰁔", "Hinspringen", "", lambda: self.seek(m["t"])),
            (chr(0xF0793), "Zum Abspielkopf holen", "", lambda: self.move_marker(m, self.playhead)),
            None,
            (ct.I["delete"], "Marker löschen", "Entf", lambda: self.delete_marker(m)),
            ("󰃢", "Alle Marker löschen", "", self.clear_markers)])
        pop.connect("closed", rename)

    def clear_markers(self):
        self.save_undo("Alle Marker entfernen")
        self.markers, self.mark_sel = [], None
        self._markers_changed()

    # ----- Aktionen aus dem Menü
    def by_id(self, iid):
        return next((i for i in self.items if i["id"] == iid), None)

    def split_at(self, iid, t):
        it = self.by_id(iid)
        if it:
            self.select(it)
            self.split(t, announce=True)

    def cut_sel(self):
        if self.sel and len(self.members(self.sel)) < len(self.items):
            self.clipboard = dict(self.sel)
        self.delete_sel()

    def close_gap_at(self, t, lane):
        on = sorted((i for i in self.items if i["lane"] == lane), key=lambda i: i["pos"])
        if any(self.locked(i) for i in on):
            return self.tab.notify("Diese Spur ist gesperrt.")
        after = [i for i in on if i["pos"] > t]
        start = max([i["pos"] + self.length(i) for i in on if i["pos"] + self.length(i) <= t + 1e-6] + [0.0])
        if not after or after[0]["pos"] - start < 1e-3:
            return self.tab.notify("Hier ist keine Lücke.")
        gap = after[0]["pos"] - start
        self.save_undo("Lücke schließen")
        for i in after:
            i["pos"] -= gap
        self.mark_dirty()
        self.after_edit()

    def detach_audio(self, iid):
        """Verknüpften Ton als eigenes Stück auf seiner Tonspur lösen; beide lassen sich danach einzeln bearbeiten."""
        it = self.by_id(iid)
        if not it or it.get("part") or not self.has_a(it) or not self.has_v(it):
            return
        self.fix_lanes()
        self.save_undo("Ton trennen")
        lane = it.pop("alane")
        nt = self.new_item(it["src"], it["s"], it["e"], it["pos"], lane)
        nt["part"] = "a"
        for k in ("vol", "mute", "nr", "wind", "ain", "aout", "axf"):
            if k in it:
                nt[k] = it.pop(k)
        it["part"] = "v"
        # Blenden des Bildes galten auch dem Ton: als reine Ton-Blenden mitnehmen
        lk = self.links().get(iid, {})
        for key, ak, side in (("tin", "ain", "in"), ("tout", "aout", "out")):
            if it.get(key) and ak not in nt and not lk.get(side):
                nt[ak] = {"d": it[key]["d"]}
        self.sel, self.picked = nt, set()
        self.mark_dirty()
        self.after_edit()

    def join_audio(self, iid):
        it = self.by_id(iid)
        if not it:
            return
        other = next((o for o in self.items if o is not it and o["src"] == it["src"] and o.get("part")
                      and o["part"] != it["part"] and abs(o["s"] - it["s"]) < 1e-3 and abs(o["e"] - it["e"]) < 1e-3), None)
        self.save_undo("Ton verbinden")
        if other is None:                                  # Gegenstück ist weg oder anders geschnitten
            if it["part"] == "a":
                self.undo_stack.pop(); self.refresh_history()
                return self.tab.notify("Das passende Bild-Stück gibt es nicht mehr.")
            it.pop("part")
        else:
            v, a = (it, other) if it["part"] == "v" else (other, it)
            for k in ("vol", "mute", "nr", "wind", "ain", "aout", "axf"):
                if k in a:
                    v[k] = a[k]
            v.pop("part")
            v["alane"] = a["lane"]
            self.items.remove(a)
            self.sel = v
        self.picked = set()
        self.mark_dirty()
        self.after_edit()

    # ================= Übergänge direkt an der Kante =================
    def neighbors(self, it, side):
        """Stück, das an dieser Kante direkt anliegt (gleiche Spur), oder None."""
        t = it["pos"] if side == "l" else it["pos"] + self.length(it)
        for o in self.items:
            if o is not it and o["lane"] == it["lane"]:
                e = o["pos"] + self.length(o) if side == "l" else o["pos"]
                if abs(e - t) < 1e-3:
                    return o
        return None

    def edge_edit(self, label, fn, tag=None):
        """Eine Änderung an der Kante; gleicher tag kurz hintereinander = ein Verlaufsschritt."""
        if tag is None or self._tf_undo != tag:
            self.save_undo(label)
            self._tf_undo = tag
        if tag is not None:
            if self._tf_timer:
                GLib.source_remove(self._tf_timer)
            self._tf_timer = GLib.timeout_add(800, self._tf_idle)
        fn()
        self.mark_dirty(False)
        self.sync_trans_ui()
        self.sync_text_ui()
        self.refresh_stage()
        self.sync_players(self.playhead, force=not self.playing)

    def audio_cut_mode(self, a, b):
        if b.get("axf"):
            return "x", b["axf"]["d"]
        if a.get("aout") or b.get("ain"):
            d = max((a.get("aout") or {}).get("d", 0), (b.get("ain") or {}).get("d", 0))
            return ("fade", d) if d > 0 else ("hard", 0.5)
        if not self.has_v(b) and self.links().get(b["id"], {}).get("in"):
            return "x", b["tin"]["d"]
        return "auto", 0.5

    def set_audio_cut(self, aid, bid, mode, d):
        a, b = self.by_id(aid), self.by_id(bid)
        if not a or not b:
            return
        b.pop("axf", None); b.pop("ain", None); a.pop("aout", None)
        if not self.has_v(b):
            b.pop("tin", None)
        if not self.has_v(a):
            a.pop("tout", None)
        if mode == "x":
            b["axf"] = {"d": d}
        elif mode in ("fade", "hard"):
            a["aout"] = {"d": d if mode == "fade" else 0.0}
            b["ain"] = {"d": d if mode == "fade" else 0.0}

    def set_audio_edge(self, iid, side, mode, d):
        it = self.by_id(iid)
        if not it:
            return
        key, vkey = ("ain", "tin") if side == "l" else ("aout", "tout")
        it.pop(key, None)
        if side == "l":
            it.pop("axf", None)
        if not self.has_v(it):
            it.pop(vkey, None)
        if mode != "auto":
            it[key] = {"d": d if mode == "fade" else 0.0}

    def edge_popover(self, iid, side):
        it = self.by_id(iid)
        if not it:
            return
        nb = self.neighbors(it, side)
        a, b = (nb, it) if side == "l" else (it, nb)
        links_ok = bool(nb) and self.has_v(a) and self.has_v(b) and self.full_frame(a) and self.full_frame(b)
        aud_cut = bool(nb) and self.has_a(a) and self.has_a(b)
        ton_ok = self.has_a(it)
        if not (self.has_v(it) or ton_ok):
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=4, margin_end=4, margin_top=2, margin_bottom=4)
        box.add_css_class("edge-pop")

        def head(text):
            l = Gtk.Label(label=text, xalign=0)
            l.add_css_class("keys-title")
            box.append(l)

        def group(opts, cur, cb, dur, cb_dur, cols):
            """Kacheln + Dauer; cb(Schlüssel, Dauer) beim Anklicken, cb_dur(Dauer) beim Drehen."""
            sp = Gtk.SpinButton.new_with_range(0.1, 10.0, 0.1)
            sp.set_digits(1)
            sp.set_value(dur)
            sp.add_css_class("pb")
            state = {"on": False}
            tiles, grp = [], None
            for key, icon, name, tip in opts:
                def press(btn, key=key):
                    if btn.get_active() and state["on"]:
                        d = cb(key, round(sp.get_value(), 2))
                        state["on"] = False
                        if d:
                            sp.set_value(d)
                        state["on"] = True
                        row.set_visible(key not in ("none", "auto", "hard"))
                tl = self.tile(icon, name, press, tip, toggle=True, active=key == cur, group=grp)
                grp = grp or tl
                tiles.append(tl)
            box.append(self.grid(tiles, cols=cols))
            row = Gtk.Box(spacing=8, visible=cur not in ("none", "auto", "hard"))
            dl = Gtk.Label(label="Dauer", xalign=0)
            dl.add_css_class("note")
            row.append(dl); row.append(sp); row.append(Gtk.Label(label="s"))
            sp.connect("value-changed", lambda s_: state["on"] and cb_dur(round(s_.get_value(), 2)))
            box.append(row)
            state["on"] = True

        if self.has_v(it):
            if links_ok:
                vid, vkey, title = b["id"], "tin", "Übergang"
                opts = [("none", self.TR_ICONS["none"], "Keiner", "Harter Schnitt")] + \
                       [(k, self.TR_ICONS[k], v[0], self.TR_TIPS.get(k, "")) for k, v in ct.TRANS.items()]
                cur = (b.get("tin") or {}).get("type", "none")
                cur = cur if cur in ct.TRANS else "none" if cur == "none" else "soft"
                if cur != "none" and (b.get("tin") or {}).get("type") not in ct.TRANS:
                    cur = "none"                          # reine Blende (aus Schwarz): hier kein Übergang
            else:
                vid, vkey = it["id"], "tin" if side == "l" else "tout"
                title = "Bild einblenden" if side == "l" else "Bild ausblenden"
                full = self.full_frame(it)
                names = {"black": ("◼", "Schwarz"), "white": ("◻", "Weiß"), "blur": ("◌", "Unschärfe"), "fade": ("◐", "Blenden"),
                         "rise": ("󰁝", "Von unten"), "slide": ("󰁔", "Seitlich"), "reveal": ("󰗴", "Aufdecken")}
                keys = ("black", "white", "blur") if full else ("fade", "rise", "slide", "reveal", "blur")
                opts = [("none", self.TR_ICONS["none"], "Keine", "Ohne Blende")] + [(k, *names[k], "") for k in keys]
                cur = ct.FADE_OF.get((it.get(vkey) or {}).get("type"), "none")
                cur = cur if cur in keys or cur == "none" else "black" if full else "fade"
            head(title)

            def set_v(key, d, vid=vid, vkey=vkey):
                nd = (ct.TRANS[key][1] if key in ct.TRANS and links_ok else ct.FADES[key][1]) if key != "none" else None
                had = (self.by_id(vid) or {}).get(vkey)
                nd = had["d"] if had and nd else nd

                def go():
                    o = self.by_id(vid)
                    if o is None:
                        return
                    if key == "none":
                        o.pop(vkey, None)
                    else:
                        o[vkey] = {"type": key, "d": nd}
                self.edge_edit("Übergang" if links_ok else title, go)
                return nd

            def dur_v(d, vid=vid, vkey=vkey):
                o = self.by_id(vid)
                if o and o.get(vkey):
                    self.edge_edit("Übergang: Dauer", lambda: o.__setitem__(vkey, {**o[vkey], "d": d}), (vid, vkey + "_pd"))
            o = self.by_id(vid)
            group(opts, cur, set_v, (o.get(vkey) or {}).get("d", 0.8), dur_v, 4)
        if ton_ok:
            head("Ton")
            if aud_cut:
                aid, bid = a["id"], b["id"]
                cur, d0 = self.audio_cut_mode(a, b)
                opts = [("auto", "󰌷" if self.has_v(b) else self.TR_ICONS["none"], "Wie Bild" if self.has_v(b) else "Keiner",
                         "Der Ton folgt dem Bild-Übergang" if self.has_v(b) else "Harter Schnitt")]
                if self.has_v(b):
                    opts.append(("hard", self.TR_ICONS["none"], "Hart", "Ton wechselt schlagartig, auch wenn das Bild überblendet"))
                opts += [("x", chr(0xF04E1), "Überblenden", "Beide laufen kurz zusammen: der alte Ton wird leiser, der neue lauter (braucht etwas Reserve: die Stücke vorher leicht kürzen)"),
                         ("fade", chr(0xF0580), "Aus + Ein", "Alter Ton blendet aus, danach blendet der neue ein")]
                group(opts, cur, lambda k, d: self.edge_edit("Ton-Übergang", lambda: self.set_audio_cut(aid, bid, k, d)), d0 or 0.5,
                      lambda d: self.edge_edit("Ton-Übergang: Dauer", lambda: self.set_audio_cut(
                          aid, bid, self.audio_cut_mode(self.by_id(aid), self.by_id(bid))[0], d), (bid, "ax_d")), 4)
            else:
                key = "ain" if side == "l" else "aout"
                af = it.get(key)
                legacy = not self.has_v(it) and (it.get("tin" if side == "l" else "tout") or {}).get("d")
                cur = ("fade" if af["d"] > 0 else "hard") if af else "fade" if legacy else "auto"
                name = "Einblenden" if side == "l" else "Ausblenden"
                opts = [("auto", "󰌷" if self.has_v(it) else self.TR_ICONS["none"], "Wie Bild" if self.has_v(it) else "Keine",
                         "Der Ton folgt der Bild-Blende" if self.has_v(it) else "Ohne Blende")]
                if self.has_v(it):
                    opts.append(("hard", self.TR_ICONS["none"], "Hart", "Keine Ton-Blende, auch wenn das Bild blendet"))
                opts.append(("fade", "󰕾", name, "Ton wird langsam lauter" if side == "l" else "Ton wird langsam leiser"))
                d0 = (af or {}).get("d") or legacy or 1.0
                group(opts, cur, lambda k, d: self.edge_edit("Ton: " + name, lambda: self.set_audio_edge(iid, side, k, d)), d0,
                      lambda d: self.edge_edit("Ton-Blende: Dauer", lambda: self.set_audio_edge(iid, side, "fade", d),
                                               (iid, key + "_d")), 4)
        x = self.x_of(it["pos"] if side == "l" else it["pos"] + self.length(it))
        self._popover(x, self.lane_y(it["lane"]) + 2, box)

    # ================= Formen =================
    def shape_tiles(self):
        return self.grid([self.tile(icon, name, lambda k=k: self.add_shape(k), f"{name} am Abspielkopf einfügen")
                          for k, (name, icon, _w, _h) in SHAPES.items()], cols=4)

    def shape_expand(self):
        self.shape_new_card.grab_focus()
        sc = self.insp_stack.get_child_by_name("edit")
        GLib.timeout_add(80, lambda: (self._scroll_to(sc, self.shape_new_card), False)[-1])

    def _scroll_to(self, sc, w):
        ok, r = w.compute_bounds(sc.get_child().get_child() if isinstance(sc.get_child(), Gtk.Viewport) else sc.get_child())
        if ok:
            sc.get_vadjustment().set_value(r.get_y())

    def add_shape(self, kind):
        _n, _i, w, h = SHAPES[kind]
        self.add_layer(SHAPE_DEFAULT | {"shape": kind, "w": w, "h": h}, "Form")

    def build_shape_card(self, p):
        c = self.card(p, "Form")
        self.shape_card = c
        self.shape_btns = {}
        tiles, grp = [], None
        for k, (name, icon, _w, _h) in SHAPES.items():
            b = self.tile(icon, name, lambda btn, k=k: btn.get_active() and self.set_txt("shape", k, "Form"), name, toggle=True, group=grp)
            grp = grp or b
            self.shape_btns[k] = b
            tiles.append(b)
        c.append(self.grid(tiles, cols=4))
        row = Gtk.Box(spacing=8)
        self.shape_cols = {}
        for key, label in (("color", "Füllung"), ("stroke", "Rand")):
            l = Gtk.Label(label=label)
            l.add_css_class("note")
            b = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
            b.connect("notify::rgba", lambda b_, _p, key=key: self.set_txt(key, "#%02x%02x%02x" % tuple(
                int(round(v * 255)) for v in (b_.get_rgba().red, b_.get_rgba().green, b_.get_rgba().blue)), "Farbe"))
            row.append(l); row.append(b)
            self.shape_cols[key] = b
        c.append(row)
        self.shape_scales = {}
        for key, label, lo, hi, step in (("w", "Breite", 1, 200, 1), ("h", "Höhe", 0.5, 200, 0.5), ("sw", "Randstärke", 0, 10, 0.2),
                                         ("radius", "Rundung", 0, 50, 1), ("fa", "Deckung innen", 0, 100, 1),
                                         ("shadow", "Schatten", 0, 100, 5)):
            r = Gtk.Box(spacing=8)
            l = Gtk.Label(label=label, xalign=0, width_chars=13)
            l.add_css_class("note")
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
            sc.set_hexpand(True); sc.add_css_class("pb")
            sc.connect("value-changed", lambda s_, key=key, label=label: self.set_txt(key, round(s_.get_value() / 100, 4), label))
            r.append(l); r.append(sc)
            c.append(r)
            self.shape_scales[key] = (sc, r)
        c.append(self.note("Lage, Größe und Drehung: in der Vorschau ziehen (Strg+Mausrad) oder unter „Anpassen“ – auch mit "
                           "Keyframes. Ein- und Ausblenden: Kante des Stücks in der Zeitleiste anklicken."))
        c.set_visible(False)

    def sync_shape_ui(self, t):
        self.shape_card.set_visible(bool(t and t.get("shape")))
        if not (t and t.get("shape")):
            return
        sp = SHAPE_DEFAULT | t
        self._txtlock = True
        self.shape_btns[sp["shape"]].set_active(True)
        for key, b in self.shape_cols.items():
            rgba = Gdk.RGBA()
            rgba.parse(sp[key])
            b.set_rgba(rgba)
        for key, (sc, row) in self.shape_scales.items():
            sc.set_value(sp[key] * 100)
        self.shape_scales["radius"][1].set_visible(sp["shape"] in ("round", "bubble"))
        self._txtlock = False
