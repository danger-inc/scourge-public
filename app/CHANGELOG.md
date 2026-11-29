# scourge – Änderungen

## 2.53.0 (2026-11-29)
- **Spurknöpfe** (Videoschnitt): Jede Spur lässt sich links ausblenden bzw. stummschalten, solo stellen und sperren.
- **Grafikkarten-Export prüft sich selbst**: Ist das Bild kaputt, wird automatisch normal exportiert. Kann die Grafikkarte eine Größe nicht (z. B. Hochkant-4K), gilt das nur für diesen Export.
- Beim Ziehen an den Rand scrollt die Zeitleiste mit, nach dem Einfügen springt sie zum neuen Clip.
- Die Zeitleiste springt beim Stummschalten und Anklicken nicht mehr an den Anfang.

## 2.52.0 (2026-11-29)
- **Bild- und Tonspuren** (Videoschnitt): Bildspuren (V1, V2 …) liegen oben, Tonspuren (A1, A2 …) darunter. Zieht man ein Stück nach oben oder unten über den Rand hinaus, taucht dort eine neue Spur auf (auch mit Alt+↑/↓). Bis zu 20 Spuren; leere lassen sich per Rechtsklick entfernen. Ältere Projekte werden beim Öffnen umsortiert.
- **Ton auf eigener Spur**: Der Ton eines Videos liegt gleich als eigener Block auf einer Tonspur, verknüpft mit dem Bild (verschieben, kürzen und teilen gemeinsam). Am Tonblock ziehen wechselt nur seine Tonspur, „Ton vom Bild trennen“ löst ihn.
- Clips nach einer Lücke bleiben in der Vorschau nicht mehr stehen.
- **Zeitleiste scrollt statt zu stauchen**: Maßstab und Spurhöhe bleiben gleich, wenn Clips oder Spuren dazukommen. Weiter herauszoomen möglich, Spurhöhe mit Strg+Umschalt+Mausrad.

## 2.51.1 (2026-11-29)
- **HDR-Export mit Grafikkarte** liefert wieder ein richtiges Bild statt grün-violettem Blockmüll.

## 2.51.0 (2026-11-29)
- **Projekte speichern** (Videoschnitt): Strg+S legt den ganzen Schnitt als `.scourge`-Datei ab, „Öffnen“, Strg+O oder Ziehen ins Fenster holt ihn zurück. Sind Dateien verschoben, fragt Scourge nach dem Ordner.
- **Klick auf eine Schnittkante** öffnet gleich die Übergänge – samt **Ton**: Einblenden, Ausblenden, Überblenden oder hart, unabhängig vom Bild.
- **Rechtsklick-Menü** in der Zeitleiste für Stücke, Ton, Marker und leere Stellen – auch **Ton vom Bild trennen** und wieder verbinden.
- **Tonspur zeigt die Lautstärke**: Die Höhe folgt Regler und Blenden, Übersteuertes wird rot.
- **Marker** anklicken, ziehen, umbenennen oder mit Entf löschen.
- **Formen**: Rechteck, Kreis, Dreieck, Linie, Pfeil, Stern, Sechseck, Herz und Sprechblase mit Farbe, Rand und Schatten.
- **Magnet auch für die Maus**: Abspielkopf und Schnittlinie rasten an Kanten, Markern und Beats ein.
- **Mehr Platz**: Größe der Bedienelemente und Spurhöhe einstellbar (T-Knopf über der Zeitleiste, Strg + / −), die rechte untere Ecke gehört wahlweise Werkzeugen oder Zeitleiste (W).
- **Zwei Finger** verschieben die Zeitleiste in alle Richtungen, so weit dort Stücke liegen; bis zu 10 Spuren.
- Texte und Sticker sind im HDR-Export nicht mehr schwarz und abgeschnitten.

## 2.50.0 (2026-11-26)
- **Lebenslauf**:
  - Beim Verschieben, Hinzufügen oder Löschen von Abschnitten bleibt das Formular an der Stelle stehen, statt nach oben zu springen.
  - Die Vorschau lässt sich zoomen (Knöpfe −/+, Strg+Mausrad oder zwei Finger auf dem Touchpad) und dann in alle Richtungen scrollen. Ein Klick auf die Prozentzahl passt die Seite wieder ein.
  - **Zwischenstände**: „stand speichern“ sichert den ganzen Lebenslauf samt Foto in eine Datei, „stand öffnen“ holt ihn zurück – praktisch für mehrere Fassungen je Bewerbung.

## 2.49.0 (2026-11-26)
- **Lebenslauf** (neue Kachel auf der Startseite): Abschnitte einfach ausfüllen, scourge setzt daraus eine fertige A4-PDF – rechts siehst du live, wie sie aussieht.
  - Vorbereitet sind Profil, Berufserfahrung, Ausbildung, Kenntnisse, Sprachen und Interessen. Weitere Abschnitte kommen mit „+ stationen“ (Zeitraum, Titel, Ort, Stichpunkte), „+ text“ oder „+ liste“ (z. B. Sprache und Niveau) dazu.
  - Jeder Abschnitt lässt sich umbenennen, verschieben, löschen und wahlweise in die Hauptspalte oder die graue Seitenspalte legen.
  - **Foto**: wird auf Bewerbungsformat (3:4) zugeschnitten und oben in die Seitenspalte gesetzt. Den Ausschnitt verschiebst du mit der Maus direkt im Foto, Mausrad oder Regler zoomen.
  - Ort, Datum (immer das heutige) und Unterschriftszeile auf Wunsch am Ende. Passt nicht alles auf eine Seite, geht es auf der nächsten weiter.
  - Deine Eingaben bleiben gespeichert, auch nach dem Schließen.

## 2.48.0 (2026-11-26)
- **Videoschnitt auf Englisch**: Alle neuen Schnitt-Funktionen (Übergänge, Tempo, Ton, Looks, Texte, Untertitel, Unkenntlich machen, Automatik, Export-Warteschlange, Tastenkürzel) sind jetzt auch in der englischen Oberfläche übersetzt.
- Die Anleitung (README) beschreibt den Videoschnitt und wie Untertitel-Erkennung und Gesichtserkennung optional installiert werden.

## 2.47.0 (2026-11-26)
- **Automatik** (Video schneiden → Schnitt → Automatik), jeweils für das markierte Stück:
  - **Stille raus**: Pausen ohne Ton werden herausgeschnitten, alles danach rückt nach – ideal für Sprech- und Vlog-Videos. Wann etwas als Pause gilt, wählst du mit Leise/Normal/Laut.
  - **Szenen teilen**: Das Stück wird an jedem Szenenwechsel geteilt.
  - **Stabilisieren**: Verwackelte Handyaufnahmen werden ruhig (auf Wunsch „Stark beruhigen“). „Original“ holt die unbearbeitete Fassung zurück.
  - **Auto-Hochkant**: Für Reels/TikTok aus einem Querformat-Video – der 9:16-Ausschnitt folgt automatisch Gesichtern oder, wenn keins da ist, der Bewegung. Danach als Keyframes frei anpassbar.
- **Aufnahme → Schnitt**: In der Bildschirmaufnahme gibt es „An offenes Projekt anhängen“ – die neue Aufnahme kommt hinten an den laufenden Schnitt, statt ein neues Projekt zu beginnen.
- Die Vorschau zeigt nach dem Öffnen eines Clips zuverlässig das richtige Bild (vorher manchmal das erste).

## 2.46.0 (2026-11-26)
- **Unkenntlich machen** (Video schneiden → Clip): Flächen über Gesichter, Kennzeichen oder Namen legen – **verwischt**, **verpixelt** oder als **schwarzer Balken**, eckig oder oval. In der Vorschau ziehen, Strg+Mausrad ändert die Größe.
  - **Gesichter finden**: Scourge sucht alle Gesichter im Stück und verwischt sie automatisch – die Flächen laufen mit, wenn sich die Person bewegt.
  - **Mitlaufen**: Eine Fläche folgt ab dem Abspielkopf dem Inhalt darunter (z. B. einem Nummernschild).
  - Die Erkennung läuft auf deinem Rechner, nichts wird hochgeladen.
- **Greenscreen** (Clip → Effekte): Grün, Blau oder eine eigene Farbe ausstanzen, mit Toleranz und weicher Kante, grüne/blaue Farbsäume werden entfernt. Darunterliegende Spuren scheinen durch – in Vorschau und Export.
- **Bewegungsunschärfe mit einem Klick** (Clip → Effekte → Leicht/Stark): wie eine Filmkamera, das Tempo bleibt gleich.

## 2.45.0 (2026-11-26)
- **Automatische Untertitel** (Video schneiden → Ton → Untertitel → „Erstellen“): Scourge erkennt das Gesprochene in den Videos (Deutsch, Englisch oder automatisch) – Musik wird dabei ignoriert. Die Erkennung läuft auf deinem Rechner, nichts wird hochgeladen, und dauert etwa halb so lang wie das Video.
- **4 Stile**: **Wort für Wort** (Reels-Stil: kurze Häppchen, GROSS, das gerade gesprochene Wort leuchtet gelb), **Klassisch** (weiß mit Kontur), **Kasten** (auf halbdurchsichtigem Hintergrund) und **Kino** (feine Serifenschrift). Dazu Lage (unten, unteres Drittel, Mitte, oben) und Größe.
- **Einfach anpassen**: Alle Zeilen stehen in einer Liste – Text direkt ändern, mit ⇤/⇥ Beginn oder Ende an den Abspielkopf setzen, Zeilen zusammenführen oder löschen, alles mit Strg+Z rückgängig. „Neu aufteilen“ bildet die Zeilen für einen anderen Stil neu. In der Zeitleiste zeigen schmale Balken unter dem Lineal, wo Untertitel stehen.
- Untertitel liegen über dem Look (werden nicht mit eingefärbt), Vorschau und Export sehen gleich aus.

## 2.44.0 (2026-11-26)
- **Texte & Titel** (Video schneiden → Schnitt → „Text“ oder **Umschalt+T**): Der Text erscheint am Abspielkopf über dem Video und lässt sich im Reiter „Clip“ direkt bearbeiten.
  - **8 Stile**: Titel, Kino (gesperrte Serifenschrift), Plakativ, Untertitel (im Kasten), Minimal, Zitat, Neon (leuchtend), Etikett.
  - Schrift, Farbe, Größe, GROSSBUCHSTABEN, weicher Schatten und Kasten einstellbar.
  - **Erscheinen und Verschwinden**: Blenden, Von unten, Seitlich, Aufdecken (von links nach rechts) oder Aus der Unschärfe.
  - Lage und Größe wie bei jeder Ebene: in der Vorschau ziehen, Strg+Mausrad, auch mit Keyframes. Der Text bleibt bei jedem Format gleich scharf und gleich groß – quer wie hochkant.
  - Vorschau und Export sehen gleich aus.

## 2.43.0 (2026-11-26)
- **Looks wie beim Colorgrading** (Video schneiden → Look): neue Regler **Film-Kurve** (weiche S-Kurve: satte Schatten, sanfte Lichter) sowie **Farbe in Schatten und Lichtern** getrennt, jeweils mit Farbton und Stärke – z. B. kühle Schatten und warme Lichter.
- **Neue und überarbeitete Vorlagen**: Kino-Film, Teal & Orange, Blockbuster, Weich & hell, Golden Hour, Vintage-Film, Moody, Nacht, Nordisch kühl, Bleach Bypass, Noir, Pastell, Matrix, Insta Pop.
- **LUTs (.cube)**: Eigene LUTs laden (z. B. Film-Emulationen oder Kamera-Profile), mit **Stärke**-Regler. Die Vorschau zeigt sie angenähert, der Export wendet sie exakt an. Rechtsklick entfernt eine LUT.
- **Farbe angleichen**: Das markierte Stück an einen anderen Clip anpassen – Helligkeit und Farbstich gleichen sich an, z. B. wenn zwei Kameras verschieden aussehen. „Zurück“ hebt es auf.
- Vorschau und Export sehen jetzt auch mit **Vignette** gleich aus (vorher war sie im Export anders geformt).

## 2.42.0 (2026-11-25)
- **Neuer Reiter „Ton“** (Video schneiden):
  - **Rauschen entfernen** je Stück (Leicht/Stark) und **Wind & Brummen** weg. „Probehören“ spielt die nächsten 5 Sekunden mit Filter vor.
  - **Gleich laut**: Jedes Stück wird auf dieselbe Lautheit gebracht – keine leisen und plötzlich lauten Clips mehr.
  - **Lautheit beim Export**: Social (−14 LUFS wie Instagram, TikTok, YouTube), Ruhig (−16) oder Film (−23).
  - **Ducking**: Musik wird automatisch leiser, sobald in einem Video gesprochen wird, und kommt danach wieder hoch (Leicht/Stark). Die Vorschau hört es mit.
  - **Beats**: „Erkennen“ findet die Beats der Musik. In der Zeitleiste erscheinen feine Striche, Stücke rasten daran ein. „Jeder Beat / 2. / 4.“ schneidet das markierte Video auf den Takt.
  - **Musik aus musicalist**: Suchen in deinen offline gespeicherten Titeln (sofort da) und im Hörverlauf (wird geladen). Ein Klick legt den Song unter das Video.
- **Stabiler**: Nach dem Wechsel zu einem anderen Projekt konnte Scourge sich mit einem Grafikfehler beenden. Videos werden jetzt ohne OpenGL angezeigt – gleich schnell, ohne Absturz.

## 2.41.0 (2026-11-25)
- **Übergänge für schöne Filme** (Video schneiden → Clip → Übergänge, am Anfang eines Stücks):
  - **Weich** – sanftes Überblenden, das weich an- und ausläuft
  - **Schwarzblende** – filmisch durch Schwarz
  - **Weißblitz** – kurzer heller Blitz, gut auf Musik-Schläge
  - **Unschärfe** – das alte Bild verschwimmt, das neue wird aus der Unschärfe scharf
  - **Zoom** – durch das Bild hindurch ins nächste, mit Bewegungsunschärfe
  - **Wischschwenk** – schneller Kameraschwenk zur Seite, richtig verwischt
- Dauer frei von 0,1 bis 3 Sekunden. Beide Stücke laufen im Übergang weiter (auch wenn es zwei Teile desselben Clips sind), der **Ton blendet mit über** – ohne Lautstärke-Loch in der Mitte. Vorschau und Export sehen gleich aus.
- **Ein- und Ausblenden**: am Anfang aus Schwarz, Weiß oder Unschärfe, am Ende in Schwarz, Weiß oder Unschärfe – mit Ton. Bei verkleinerten Stücken (Bild-im-Bild, Sticker) wird stattdessen sanft ein- und ausgeblendet.
- **T** setzt „Weich“ am Schnitt, der dem Abspielkopf am nächsten ist. **Auf alle Schnitte** setzt den Übergang zwischen alle Stücke einer Spur – praktisch für Diashows.
- In der Zeitleiste zeigt eine kleine Fliege den Übergang über der Schnittkante, Dreiecke zeigen Ein- und Ausblenden.

## 2.40.0 (2026-11-25)
- **Tempo & Zeit** (Video schneiden → Clip): Zeitlupe (¼×, ½×), schneller (2×, 4×) oder ein eigenes Tempo von 0,1× bis 10×. Der Ton läuft mit, ohne Mickymaus-Stimme.
- **Tempo-Rampen**: „Schnell → Zeitlupe“, „Zeitlupe Mitte“ und „Schnell Mitte“ – das Tempo gleitet innerhalb des Stücks.
- **Flüssige Zeitlupe**: Statt Bilder zu doppeln, werden die Zwischenbilder aus der Bewegung berechnet.
- **Rückwärts** abspielen, auch zusammen mit Tempo und Rampen.
- **Bewegungsunschärfe** „Leicht“ (wie eine Filmkamera) oder „Stark“ – besonders schön bei Zeitraffer und schnellen Schwenks.
- Der neue Clip wird im Hintergrund auf allen Kernen berechnet (Fortschritt in der Karte), du kannst währenddessen weiterschneiden. Danach ersetzt er das Stück, alles dahinter rückt mit, Keyframes wandern mit. „Original“ oder Strg+Z holt das alte Stück zurück.
- **Standbild**: Das Bild am Abspielkopf wird 2 Sekunden angehalten, der Rest rückt nach hinten.
- **Zwischenbilder beim Export** (Format → Zwischenbilder → „Berechnen“): Ist die Projekt-Bildrate höher als die der Clips (z. B. 60 aus 30), wird die Bewegung dazwischen berechnet statt Bilder zu wiederholen.

## 2.39.0 (2026-11-25)
- **Keyframes** (Video schneiden → Clip): Position, Größe, Drehung und Deckkraft lassen sich animieren. ◇ neben einem Regler setzt an der Abspielposition einen Keyframe. Bewegst du den Regler danach an einer anderen Stelle (oder ziehst das Stück in der Vorschau), entsteht dort der nächste. Dazwischen gleitet der Wert weich hinüber. ◆ zeigt, dass genau hier ein Keyframe liegt, ein Klick darauf entfernt ihn.
- In der Zeitleiste zeigen kleine Rauten, wo ein Stück Keyframes hat. **Strg+← / Strg+→** springt zum vorigen/nächsten.
- **Ranzoomen** (Karte „Animation“): ein Klick, und das Stück zoomt über seine ganze Länge langsam von 100 auf 115 % – der bekannte Effekt für Fotos.
- „Entfernen“ in der Karte „Animation“ löscht alle Keyframes des Stücks, der Wert an der Abspielposition bleibt stehen. Teilen und Kopieren nehmen die Bewegung mit.

## 2.38.0 (2026-11-25)
- **Neuer Reiter „Clip“** (Video schneiden): Für das markierte Stück lassen sich Position, Größe, Drehung und Deckkraft einstellen. Dazu kommen Zuschneiden (links, oben, rechts, unten), Spiegeln und „Füllen“ oder „Einpassen“ je Stück. Ein Doppelklick auf einen Regler setzt ihn zurück, „Vollbild“ setzt alles zurück.
- **Bild-im-Bild**: Mit einem Klick kommt ein Video klein in eine Ecke (oben/unten, links/rechts). Darunter läuft das Video der tieferen Spur weiter – Vorschau und Export zeigen beide Ebenen, auch mehrere übereinander.
- **Direkt in der Vorschau**: Ein Klick wählt das Stück unter dem Zeiger, Ziehen verschiebt es, **Strg+Mausrad** ändert die Größe. Das markierte Stück hat einen gelben Rahmen. Mit „Magnetisch“ rastet es in der Mitte ein.
- **Bilder und Sticker**: PNG, JPG und WebP lassen sich hinzufügen (auch per Ziehen ins Fenster). Ein PNG mit Transparenz kommt als **Sticker** klein über das Video an den Abspielkopf, ein Foto hinten an die Folge. Ein Bild ist zunächst 5 Sekunden lang, durch Ziehen an der Kante wird es länger oder kürzer. Fotos werden richtig herum gedreht.
- Die Tasten **1–6** wählen jetzt die Reiter Medien, Schnitt, Clip, Look, Format und Export.

## 2.37.0 (2026-11-25)
- **Exporte laufen im Hintergrund** (Video schneiden): Während ein Export läuft, kannst du weiterschneiden, ein anderes Projekt öffnen oder das Fenster schließen. Exportiert wird genau der Stand vom Klick auf „Exportieren“.
- **Warteschlange**: Mehrere Exporte nacheinander einreihen, z. B. Reel und YouTube-Fassung. Die Liste unter „Export“ zeigt für jeden Export Fortschritt, Restzeit und Tempo. Fertige lassen sich öffnen oder im Ordner zeigen, wartende und laufende abbrechen. In der Leiste steht der laufende Export mit „+2“ für die wartenden.
- Ist das Scourge-Fenster zu, meldet sich ein fertiger Export als **Systembenachrichtigung**.
- **Vollbild-Vorschau** (Knopf in der Leiste oder **Umschalt+F**): Vorschau im Vollbild, mit zwei Bildschirmen auf dem anderen. Sie zeigt den Projektrahmen und den Look, Leertaste, J/K/L und die Pfeile funktionieren weiter. Esc oder Doppelklick schließt.
- **Sicherer Bereich für Reels, Stories, TikTok und Shorts**: Bei diesen Vorlagen zeigt das Raster (G) rot die Stellen, die die App mit Name, Text und Knöpfen verdeckt – in der normalen Vorschau und im Vollbild.

## 2.36.0 (2026-11-25)
- **Vorlagen für Instagram, TikTok und YouTube** (Video schneiden → Format): Reel, Story, Beitrag 4:5, Quadrat, TikTok, Shorts, YouTube und YouTube 4K setzen Seitenverhältnis, Auflösung und Bildrate mit einem Klick. Ist dein Schnitt länger, als die Plattform erlaubt (z. B. Story über 1 Minute), steht unter „Format“ eine Warnung.
- **Eigene Formate**: Seitenverhältnis (z. B. 2:1), Auflösung (kurze Seite in Pixeln) und Bildrate (z. B. 29,97) lassen sich frei eingeben. Neu sind auch 3:2, 1440p und 120 Bilder/s.
- **Ausgabe mit anderer Bildrate als die Clips**: Stellst du mehr Bilder/s ein, als die Clips haben, erklärt ein Hinweis, dass die fehlenden Bilder wiederholt werden.
- **Viel schnellerer Export über die Grafikkarte** (Kachel „Grafikkarte“, MP4, an, wenn verfügbar): bei 4K etwa 2× schneller, bei HDR etwa 5×. Klappt es auf einem Rechner nicht, exportiert Scourge automatisch normal und merkt sich das.
- **Zielgröße in MB**: unter „Dateigröße“ z. B. 10 MB für Discord, 25 für Mail. Wird die Datei doch größer, kodiert Scourge sie automatisch noch einmal kleiner. Ein Hinweis zeigt vorher, ob die Größe für die Länge reicht.
- **Titelbild**: Abspielkopf auf ein schönes Bild stellen, „Dieses Bild“ – beim Export landet es als JPG neben dem Video (z. B. als Reel-Titelbild hochladen). Im Lineal markiert ein kleines Symbol die Stelle.
- MP4-Exporte sind jetzt so eingestellt, dass Instagram, TikTok und YouTube sie problemlos annehmen. Der Exportieren-Knopf steht gleich unter dem Dateiformat.

## 2.35.0 (2026-11-25)
- **Löschen oder Entfernen** (Video schneiden): **Löschen** (Entf) nimmt das Stück weg, die Lücke bleibt. **Entfernen** (Umschalt+Entf) lässt alles danach auf der Spur nachrücken. Ist nichts markiert und steht der Abspielkopf in einer Lücke, schließt Umschalt+Entf diese Lücke. Der Schalter „Lücke zu“ entfällt dafür.
- **Marker**: Mit **B** oder der Kachel „Marker“ setzt du am Abspielkopf ein Fähnchen ins Lineal. Stücke und der Abspielkopf rasten daran ein, ↑/↓ springt auch zu Markern. In der Karte „Marker“ kannst du sie umbenennen, anspringen und löschen. Marker werden mit dem Zwischenstand gemerkt.
- **Gruppen**: Mit **Umschalt+Klick** markierst du mehrere Stücke, mit **Strg+G** (oder der Kachel „Gruppieren“) verbindest du sie. Gruppierte Stücke tragen ein ∞ und werden zusammen verschoben (Maus und Alt+Pfeile), gelöscht und entfernt. **Strg+Umschalt+G** löst die Gruppe. Passt die Gruppe an der Zielstelle nicht hin, bleibt sie, wo sie war.
- **Verlauf**: Die neue Karte „Verlauf“ unter „Schnitt“ listet jeden Schritt mit Namen (Teilen, Verschieben, Löschen …). Ein Klick springt dorthin zurück, rückgängig gemachte Schritte stehen blass darunter und lassen sich ebenso wiederherstellen.

## 2.34.0 (2026-11-25)
- **Video schneiden stürzt nicht mehr ab, wenn du viele Videos auf einmal hinzufügst.** Vorher konnten die Vorschaubilder so viel Arbeitsspeicher belegen, dass das System Programme beenden musste. Jetzt entstehen sie nacheinander.
- **Mediathek zeigt, was schon im Schnitt ist**: Clips in der Zeitleiste tragen „✓ 2×“, unbenutzte sind abgedunkelt und gestrichelt mit „0×“. Ein Klick auf einen unbenutzten Clip legt ihn hinten in die Zeitleiste.
- **Vom Handy**: neue Karte unter „Medien“ mit den neuesten Videos aus ~/Videos/Handy. Was du noch nie in ein Projekt geholt hast (letzte 14 Tage), ist mit **NEU** markiert. Klick legt das Video in die Zeitleiste, „Alle gesehen“ entfernt die Markierungen.
- **Export-Fortschritt gut sichtbar**: Prozent, Restzeit und Tempo, dazu **Abbrechen**. Während des Exports steht oben in der Leiste die Prozentzahl – auch wenn du in einem anderen Reiter bist (Klick führt zum Export).
- **Viele neue Tastenkürzel** – die Übersicht öffnet der Tastatur-Knopf in der Leiste oder **?**:
  - **J / K / L** wie in Profi-Programmen: rückwärts, Stopp, vorwärts; mehrfach drücken = 2×, 4×, 8×. K halten + J/L = ein Bild zurück/vor.
  - **Alt+← →** verschiebt das markierte Stück um ein Bild (mit Umschalt 1 s), **Alt+↑ ↓** auf eine andere Spur.
  - **, .** Anfang des Stücks ein Bild früher/später, mit Umschalt das Ende.
  - **N** magnetisch, **G** Raster, **Strg+L** Schleife, **1–5** Reiter, **Strg+I** hinzufügen, **Strg+S** merken, **Strg+Umschalt+E** exportieren.
- **Raster** (Kachel unter „Schnitt“ oder G): Drittel-Linien und Mitte in der Vorschau.

## 2.33.0 (2026-11-25)
- **Video schneiden ruckelt nicht mehr**: 4K-, HDR- und 10-bit-Videos (z. B. vom Handy) bekommen im Hintergrund eine leichte Vorschau-Kopie – unten links steht „Vorschau wird vorbereitet … %“. Danach läuft die Vorschau flüssig und in richtigen Farben. Exportiert wird immer aus den Originalen.
- **Leeres Projekt**: Die Kachel „Video schneiden“ öffnet ein neues Projekt, ohne dass du zuerst ein Video wählen musst. Dort: Medien hinzufügen, Format wählen, von YouTube laden – oder ein zuletzt bearbeitetes Projekt weitermachen.
- **Format wie ein Profi-Projekt** (Reiter „Format“): Seitenverhältnis (Wie Clip, Quer 16:9, Hochkant 9:16, Quadrat, 4:5, Kino 21:9), Auflösung (720p, 1080p, 4K), Bildrate (Wie Clip, 24, 25, 30, 50, 60), **HDR** (HLG 10-bit, als H.265) und „Füllen“ oder „Einpassen“. Die Vorschau zeigt den Rahmen gleich im gewählten Format. Die Einstellungen werden mit dem Zwischenstand gemerkt.
- **Neu aufgeräumt**: rechts ein Inspektor mit den Reitern Medien, Schnitt, Look, Format und Export; alle Werkzeuge als Kacheln statt Listen. Darunter eine Leiste mit Werkzeug, Abspielen und Zoom.
- HDR-Handyvideos sehen im normalen (SDR-)Export nicht mehr blass aus, sie werden richtig umgerechnet.

## 2.32.0 (2026-11-25)
- **Video schneiden: YouTube-Links** – Link in der Karte „Clips“ einfügen, dann **Als Musik** (Enter, MP3 landet auf einer eigenen Spur unter dem Video) oder **Als Video** (MP4 wird hinten angehängt). Die Dateien liegen in ~/Videos/YouTube.
- **Looks (Farbprofile)**: Neue Karte „Look“ mit fertigen Profilen – Teal & Orange, Blockbuster, Bleach Bypass, Noir, Vintage-Film, Golden Hour, Nordisch kühl, Moody, Matrix, Pastell, Insta Pop. Regler für Belichtung, Kontrast, Sättigung, Temperatur, Tönung, Verblassen, Vignette und Körnung, dazu Kinobalken 2.39:1. Die Vorschau zeigt den Look live, der Export sieht genauso aus (Körnung nur im Export). Eigene Looks speichern, Rechtsklick löscht sie. Der Look wird mit dem Zwischenstand gemerkt.
- **Export als Insta Reel 9:16** (1080×1920): Das Bild füllt das Hochformat, die Ränder werden mittig abgeschnitten.

## 2.31.1 (2026-11-21)
- Netz-Monitor: Fehlermeldung beim Schließen des Reiters behoben.

## 2.31.0 (2026-11-21)
- **Neue Kachel „Netz-Monitor“** (system & hardware): zeigt live, welche Programme auf dem Laptop und welche Apps auf dem Handy (per USB-Debugging/adb) wohin verbunden sind – Ziel mit Hostname, Port, gesendete/empfangene Daten (Laptop). Rot „NEU“ = ein Programm spricht mit einem Ziel, das es noch nie kontaktiert hat; gelb = ungewöhnlicher Port. „nur auffällige“ blendet den Rest aus. Ohne Root, es werden keine Inhalte mitgelesen.

## 2.30.0 (2026-11-17)
- **„PDF bearbeiten“ steckt jetzt in scourge-pdf** (die Kachel in Scourge ist weg): Oben links wechselst du wie in Affinity zwischen **bearbeiten** (lesen, markieren, Text, Unterschrift) und **seiten** (hinzufügen, löschen, drehen, umsortieren). Der Schalter arbeitet an genau der Datei, die im Tab offen ist – Anmerkungen werden beim Wechsel gesichert, gespeicherte Seitenänderungen siehst du sofort im Editor („weiter bearbeiten“).
- **Zoom wie bei Apple**: Strg+Mausrad, Pinch und Strg +/− zoomen weich auf die Zeigerposition (bzw. die Mitte der zwei Finger) – nichts springt mehr, der Punkt unter dem Finger bleibt stehen, auch seitlich.
- **Kommentare öffnen**: Klick auf eine Notiz oder Markierung mit Kommentar zeigt den ganzen Verlauf; Texte lassen sich ganz oder teilweise markieren und kopieren, dazu „alles kopieren“.
- **Strg+Tab** springt zur zuletzt geöffneten PDF (nochmal drücken = zurück), auch nach einem Neustart.
- **Strg+F** öffnet eine Suchleiste oben rechts im PDF (wie in notist), sucht beim Tippen; **Enter** springt zum nächsten Treffer, Umschalt+Enter zum vorherigen, Esc schließt.
- **Formen**: Rechtsklick auf das Formen-Symbol wählt die Art (Rahmen, Ellipse, Linie, Pfeil).

## 2.29.0 (2026-11-13)
- **Neue Kachel „PDF bearbeiten“**: Seitenübersicht mit Miniaturen. Seiten **hinzufügen** – andere PDFs anhängen, Bilder als neue Seiten (auf A4 oder in Bildgröße) oder leere Seiten – wahlweise am Ende, am Anfang oder nach der ausgewählten Seite. Dazu löschen, drehen (Doppelklick oder R), duplizieren, per Ziehen umsortieren, Auswahl als neue PDF extrahieren, Rückgängig/Wiederholen. Neu eingefügte Seiten haben einen grünen Rahmen.
- **„in scourge-pdf weiter bearbeiten“**: speichert (das Original wird vorher gesichert) und öffnet die PDF sofort im PDF-Editor für Text, Markierungen und Unterschrift. Auch „speichern unter …“ und eine neue PDF nur aus Bildern.

## 2.28.0 (2026-11-11)
- **PDF: Kommentare lesen und beantworten**: Neuer Reiter „Kommentare“ in der Seitenleiste (F9) listet alle Notizen, Markierungen und Kommentare mit Seite, Art, Autor, Datum, markiertem Text und Kommentartext (auch aus Acrobat & Co.); Texte lassen sich markieren und kopieren, ein Klick auf die Kopfzeile springt zur Stelle. „↩ Antworten“ hängt eine Antwort an den Kommentar (mit deinem Namen, einstellbar unter Eigenschaften); Antworten lassen sich löschen.
- **Hover-Popups**: Zeiger über einer Notiz oder Markierung mit Kommentar zeigt den ganzen Verlauf samt Antworten.
- **Drucken** (Strg+P, Menü ⋮): Systemdruckdialog, Seiten mit Anmerkungen.
- **Eigenschaften**: Titel, Autor, Thema, Stichwörter bearbeiten, dazu Dateiinfos.
- **Lesezeichen**: Im Reiter „Gliederung“ setzen, umbenennen und löschen – werden ins PDF geschrieben (Strg+Z macht es rückgängig).
- **Seiten zuschneiden**, **Seitenzahlen / Kopf- und Fußzeile** (mit {seite} {seiten} {datum} {datei}) und **Wasserzeichen** im Menü ⋮, alle rückgängig machbar.
- **Formen und Stempel**: Das Werkzeug „formen“ zeichnet Rahmen, Ellipse, Linie und Pfeil (Art rechts wählen); neues Werkzeug „stempel“ (M) setzt ENTWURF, GEPRÜFT, GENEHMIGT … oder das Datum per Klick, mit Vorschau.

## 2.27.0 (2026-11-06)
- **Zeitleiste wie in DaVinci Resolve**: Mausrad/Trackpad scrollt die Zeitleiste seitwärts, Strg- oder Alt-Rad und Pinch zoomen genau an der Zeigerposition (bis auf Einzelbild-Ebene, 128×), mittlere Maustaste zieht die Ansicht, Umschalt-Rad scrollt die Spuren. Sichtbarer Scrollbalken, Zoomregler stufenlos, Knopf „Einpassen“; Tasten +/−, Umschalt+Z (alles zeigen), F (Auswahl füllt die Zeitleiste).
- **Fehlende Schnittfunktionen**: Wiederholen (Strg+Y), Kopieren/Einfügen/Duplizieren (Strg+C/V/D), Auf/Ab springt zum vorigen/nächsten Schnittpunkt, Lautstärke (0–200 %) und Stumm (M) je Stück – in Vorschau, Export und Zwischenstand.

## 2.26.0 (2026-11-04)
- **Gleiche Höhen und Abstände**: Seiten, Zoom, Suche und Speichern-Container sind gleich hoch; Abstand Kopfzeile → obere Reihe → Werkzeugleiste → PDF-Anfang überall gleich.
- **Kompakter**: Abstände zwischen Kopfzeile, Reihen und Seite halbiert, das PDF beginnt weiter oben (auch im halben Fenster).
- **Halbes Fenster**: Seiten/Zoom und Suche/Aktionen stehen bei schmalem Fenster in eigenen Zeilen, jede Zeile so breit wie die Werkzeugleiste darunter, mit gleichen Abständen; nichts läuft mehr aus dem Bild.
- **Kopfzeile bündig**: Die Suche füllt den freien Platz, die Werkzeugleiste ist eine durchgehende Leiste (Werkzeuge links, Stil rechts) – keine zufällig endenden Container mehr; Speicherstatus als kleiner Punkt statt langem Text.
- **Kopfzeile springt nicht mehr**: Beim Wechsel des Werkzeugs (Text, Stift, Rahmen …) bleibt die Werkzeugleiste gleich hoch und breit, die Seite darunter rutscht nicht mehr. Rückgängig/Wiederholen/Speichern bleiben beim Statuswechsel („speichert …“, „gespeichert“) an ihrem Platz.
- **Weicher Seitenwechsel**: Seite vor/zurück (Knöpfe, Pfeil links/rechts, Bild ↑/↓), Seite springen, Suchtreffer, Links, Gliederung und Miniaturen gleiten wie das Pfeiltasten-Scrollen.
- **Rechtsklick auf der Seite** öffnet ein Menü: Textfeld bearbeiten/löschen, Markierung, Strich, Rahmen oder Notiz löschen, Auswahl kopieren/markieren, „text hier schreiben“; im Textfeld ausschneiden/kopieren/einfügen/Textfeld löschen.
- **Unterstreichen im Textfeld**: Knopf U und Strg+U, auch für einzelne Wörter; bleibt beim Speichern, Bearbeiten und Verschieben erhalten.
- **Waybar nach Vollbild**: Ein „volles Fenster“ (maximiert) zählt für die Waybar nicht mehr als Vollbild – nach F11 und Esc kommt sie zurück.

## 2.25.0 (2026-11-04)
- **scourge-pdf: Vollbild** (F11 oder Knopf 󰊓 oben): nur das PDF, ohne Tabs, Kopfzeile und Statuszeile; Esc beendet.
- **Unabhängige Instanzen**: Ein von außen geöffnetes PDF (Dateimanager, `scourge-pdf datei.pdf`) wird nur dann als neuer Tab in einer Instanz geöffnet, wenn deren Fenster auf dem aktuellen Workspace liegt – sonst startet eine eigene neue Instanz.
- **OSINT-Knopf in scourge-pdf** öffnet den neuen **Datei-Check in reconist** (Metadaten, Autor, GPS, versteckter Text, Bereinigen).
- **Schriftgröße bis 500 pt** (vorher 72).
- **Strg+C nach dem Markieren** funktioniert sofort (auch aus dem Auswahl-Menü heraus und nach dem Textmarker).
- **Langer Text** bleibt beim Speichern in einer Zeile (kein Umbruch am Rahmen mehr), und der Cursor sitzt auch in langen Zeilen genau: die Zeichenbreiten werden nicht mehr gerundet.

## 2.24.0 (2026-11-04)
- **Rechtsklick auf einen PDF-Tab** öffnet ein Menü: **in neuem Fenster öffnen** (eigenes Fenster, der Tab hier schließt), umbenennen (weiter auch per Doppelklick), im Ordner zeigen, Pfad kopieren, Tab schließen, andere Tabs schließen.
- **Aufgeräumte Kopfzeile im PDF-Editor**: Seiten, Zoom, Suche und Speichern/Rückgängig sitzen in eigenen Behältern in einer Zeile, darunter Werkzeuge und Stil (Farbe, Schrift, Größe); leere Behälter werden ausgeblendet.
- **Leseposition wird gemerkt**: Seite, Stelle und Zoom je Datei – auch nach Tab zu, Hintergrund oder erneutem Öffnen (z. B. aus dem Dateimanager im Vollbild).
- **Pfeiltasten Hoch/Runter scrollen weich** (gleiten aufs Ziel, auch bei gehaltener Taste) statt in ruckelnden Sprüngen.
- **Cursor im Textfeld** sitzt jetzt auf Schrifthöhe an der Stelle des nächsten Buchstabens und folgt dem Tippen sofort.

## 2.23.0 (2026-11-04)
- **Textfelder im PDF-Editor**: Ein Textfeld lässt sich jetzt per Ziehen **verschieben** (über dem Feld erscheint ein blauer Rahmen mit Griff; Klick bearbeitet wie bisher, Ziehen am Griff oder Rand verschiebt auch während des Tippens). Im Feld gibt es eine **Auswahl** (Maus ziehen, Doppelklick = Wort, Dreifachklick = Zeile, Umschalt+Pfeile, Strg+Pfeile für Wörter, Strg+A/C/X/V). **Teile eines Feldes** lassen sich einzeln formatieren – Schrift, Größe, Farbe, fett (Strg+B) und kursiv (Strg+I); ohne Auswahl gilt die Änderung fürs ganze Feld. Gemischt formatierte Felder bleiben nach Speichern und Wiederöffnen bearbeitbar.
- **Umrandung enger am Inhalt**: Rahmen beim Tippen, beim Überfahren und beim Radierer passen jetzt genau um den gesetzten Text (statt um den PDF-Rahmen mit Luft); auch die Trefferfläche zum Anklicken.
- **Pfeiltasten blättern exakt**: Links/Rechts (und Bild ↑/↓) springen immer eine Seite, auch nach Hochscrollen oder auf den letzten Seiten; die Seitenpositionen summierten sich bei Seiten mit Nachkommastellen (A4) um bis zu einen Pixel pro Seite, wodurch die Ansicht „ein bisschen“ danebenlag.

## 2.22.0 (2026-11-03)
- Interne Verbesserungen und Aufräumarbeiten.

## 2.21.0 (2026-11-03)
- Interne Verbesserungen und Aufräumarbeiten.

## 2.20.0 (2026-11-03)
- Interne Verbesserungen und Aufräumarbeiten.

## 2.19.1 (2026-11-03)
- **Waybar-Pille ohne Breitenschwankung**: Beim Wechsel wurde die mittlere Insel kurz 1–2 px schmaler (GTK rundet die gegenläufigen Paddings einzeln ab). Das Wachsen des aktiven Felds läuft jetzt in ganzen Pixelstufen; „Federn“ ist wieder Variante C (Farbe federt, Feld wächst).
- **Waybar-Pille gleitet**: neue Pillen-Arten „Gleiten“ und „Gleiten mit Federn“ (Standard). Eine einzige, durchgehende Pille wandert von Feld zu Feld (jedes Feld zeichnet dieselbe Pille, um die Entfernung zur aktiven Zahl verschoben); workspace.py gibt dazu je Feld die Klassen active/p0/pp1…/pm1… aus.
- **Straffe Feder** ist jetzt der Standard für den Desktop-Wechsel (Schieben, steife Feder), mit federnder Waybar-Pille. Neu in „Animationen & Energie“: Art der Pille (Überblenden, Nachleuchten, Federn) und die Voreinstellung „Straffe Feder".

## 2.19.0 (2026-11-02)
- **Animationen & Energie** (System & Hardware): Desktop-Wechsel einstellbar – Art (Schieben, Schieben + Überblenden, Senkrecht, Überblenden), Verlauf (Sanft, Gleiten, Weich, Federnd, Linear), Dauer in ms und Voreinstellungen. Gilt auch für 3-Finger-Wischen und Super+Scroll. Standard = Original (Überblenden, 190 ms); weichere Voreinstellungen wählbar. Messung: Hyprland rechnet beim Wechsel mit ~100 % eines Kerns, daher wirken längere Animationen ruckelig. Dazu Energiesparmodus (Profil, Animationen/Blur aus, automatisch bei x % Akku) und die Wechsel-Animation der Apps an einer Stelle.
- **Waybar-Pille**: Die Markierung des aktiven Desktops blendet weich über (Dauer einstellbar). Ab Desktop 5 bleiben die vier Felder stehen und rutschen durch (2 3 4 5), statt dass die aktive Nummer fehlt; innerhalb des Fensters bleibt es ruhig.

## 2.18.1 (2026-11-02)
- **Ruckelfreie Aufnahme**: Während einer Bildschirmaufnahme liefen alle Animationen zäh, weil `wf-recorder` den Compositor mit rund 90 % CPU auslastete. Scourge nimmt jetzt mit `wl-screenrec` auf, sobald es installiert ist (Hyprland bleibt dabei bei ca. 20 %); sonst weiter mit `wf-recorder`. Der Installer bietet es optional an (`cargo install wl-screenrec --root ~/.local`). Bei ruhigem Bildschirm speichert es weniger Bilder pro Sekunde (variable Bildrate).

## 2.18.0 (2026-11-01)
- **Scroll-Ende**: Wer am Ende einer Seite weiterscrollt, sieht aus der Kante einen Verlauf aus ░ ▒ ▓ █ aufsteigen, am Mauszeiger am höchsten. Die Liste bewegt sich dabei nicht und der Effekt läuft ohne Überschwingen aus. Er erscheint nur, wenn kein umgebendes Scroll-Fenster mehr weiterscrollen kann. Abschalten: `"scroll_end": false` in ~/.config/rice-apps/settings.json oder Energiesparmodus.

## 2.17.1 (2026-10-28)
- **Englisch** wird jetzt auch in der veröffentlichten Fassung mitgeliefert (die Übersetzungstabelle fehlte in 2.17.0).

## 2.17.0 (2026-10-28)
- **English**: die Oberfläche gibt es jetzt auch auf Englisch (Zahnrad → sprache: automatisch, Deutsch oder English; ohne Einstellung folgt Scourge der Systemsprache). Übersetzt sind die Startseite, Aufnahme, Meme-Editor, Studio, Komprimieren, Umwandeln, Schnitt, PDF-Editor, Einstellungen und die Datei-Prüfung; einige Spezialseiten (Hyprland, Systemeinstellungen) bleiben vorerst Deutsch.
- **Bilder komprimieren**: Ganze Ordner (auch mit Unterordnern) ziehen oder wählen, Dateinamen nach Vorlage (`{name}`, `{nr}`, `{datum}`, `{breite}`, `{höhe}`), Verkleinern in Prozent (75/50/25 %) zusätzlich zur längsten Seite, einzelne Bilder per ✕ aus der Liste nehmen. Originale werden nie überschrieben.
- **Meme-Editor**: Bild drehen und spiegeln (mit Strg+Z), **Freistellen** (einfarbigen Hintergrund durchsichtig machen, ohne KI), JPG-Export legt Transparenz auf Weiß. **Animierte GIFs** lassen sich als Meme bearbeiten und wieder als animiertes GIF speichern.
- **Meme-Vorlagen**: eigene Bilder sammeln (aus dem Editor oder per Ziehen) und mit einem Klick im Editor öffnen; neue Kachel auf der Startseite.
- **Verlauf**: Rückgängig/Wiederholen (Strg+Z), eigene Verläufe speichern, der letzte Stand bleibt beim nächsten Start erhalten, und **als Hintergrundbild setzen** (awww, swww, GNOME, KDE, Cinnamon, MATE, Xfce, swaybg, feh).
- **Einstellungen an einer Stelle**: Aufnahme- und Bilder-Ordner, Sprache, Neustart-Knopf und „Willkommens-Hinweis wieder zeigen“.
- **Erster Start**: Willkommens-Karte auf der Startseite („Verstanden“ blendet sie dauerhaft aus).
- **Datei ablegen überall**: Eine Datei, die auf eine Seite ohne eigenes Ablegen fällt (Aufnahme, Werkzeuge …), wird wie auf der Startseite geöffnet. Im Editor mit Änderungen kommt stattdessen ein Hinweis.
- **Aufnahme auf anderen Systemen**: GNOME, KDE, X11 und Windows bekommen statt einer Fehlermeldung einen Hinweis, womit dort aufgenommen wird.

## 2.16.0 (2026-10-28)
- **Aufnahme**: Ton jetzt auch „Beides“ (Systemton und Mikrofon gemischt) mit Mikrofon-Auswahl, Countdown (aus/3/5/10 s) und „Stopp nach“ (1 Minute bis 1 Stunde), optional **Kamera-Blase** (runde Vorschau unten rechts, wird mit aufgenommen) und **Maus hervorheben** (gelber Ring um den Zeiger). „Danach im Schnitt öffnen“ lässt sich abschalten. Die Auswahl wird gemerkt. Der Ring braucht gtk4-layer-shell, Klicks lassen sich ohne Eingabe-Rechte nicht erkennen.
- **PDF-Seitenleiste** (Knopf links oben oder F9): Miniaturen, Gliederung (Lesezeichen) und alle Suchtreffer mit Textauszug.
- **Seiten verwalten** (per Miniatur): drehen, löschen, verdoppeln, per Ziehen umsortieren, PDFs einfügen oder ans Ende hängen, Auswahl als neue PDF speichern, PDF in Teile zerlegen. Alles lässt sich mit Strg+Z zurücknehmen (bis zu 12 Schritte), das Original wird vorher gesichert.
- **Unterschrift**: einmal zeichnen, danach mit dem Werkzeug „Unterschrift“ (S) per Klick auf die Seite setzen (echte PDF-Anmerkung).
- **Formulare ausfüllen**: Textfelder, Ankreuzfelder und Auswahllisten per Klick; Felder sind blau hinterlegt (abschaltbar).
- **Schwärzen** (X): Bereiche aufziehen oder „Alle Treffer schwärzen“ bei der Suche; „Endgültig schwärzen“ macht die Seiten zu Bildern, der Inhalt ist wirklich weg.
- **Passwortschutz** setzen und entfernen; **Texterkennung (OCR)** für gescannte Seiten, wenn tesseract installiert ist.

## 2.15.0 (2026-10-27)
- **Dokumente umwandeln** (neue Kachel auf der Startseite): PDFs zusammenfügen (Reihenfolge per ▲▼, pro PDF ein Seitenbereich wie „1-3, 5, 8-“, Bilder werden eigene Seiten), Seiten behalten/löschen/in Einzelseiten oder n-Seiten-Teile teilen/drehen/umkehren, PDF verkleinern sowie PDF ⇄ Bild (PNG/JPG/WebP, wählbare Auflösung) ⇄ Text ⇄ Word/ODT/HTML/Markdown. Word, Excel und PowerPoint gehen mit LibreOffice, Markdown und EPUB mit pandoc; was fehlt, steht oben auf der Seite. Originale bleiben unverändert.
- **Akku-Warnung**: Fällt der Akku unter 20 % (und noch einmal unter 10 %), kommt eine Meldung – auch wenn Scourge nur im Hintergrund läuft. Abschaltbar im Zahnrad unter „verhalten“.
- **PDF-Zoom mit zwei Fingern**: Die Ansicht scrollte beim Zusammen-/Auseinanderziehen weit weg; jetzt bleibt die Bildmitte an ihrer Stelle, und Rest-Scrollbewegungen während der Geste werden ignoriert.

## 2.14.1 (2026-10-27)
- **Fenster verschieben (GNOME/KDE/Debian)**: Die Funktion fehlte in der veröffentlichten Fassung ganz; jetzt lässt sich das Fenster am Kopf ziehen, auch auf den Reitern (bei mehreren Reitern: senkrecht ziehen, waagerecht ordnet sie um).
- **Scrollen**: Im Glas-Modus ruckelte es alle paar Bilder; behoben.
- **Changelog**: Fenster öffnet auch mit älterem GTK.

## 2.14.0 (2026-10-27)
- **Wechsel-Animation**: Der Wechsel zwischen Hell und Dunkel (und zwischen Designs) läuft als Scanbalken über den ganzen Bildschirm. Alle Fenster, die Leiste und das Terminal wechseln darunter im selben Moment, hinter dem Balken steht das neue Design. An/aus und Dauer (Standard 1,5 s) stehen in der Designauswahl der Einstellungen.

## 2.13.0 (2026-10-27)
- **divist** (neuer Taschenrechner der Suite) ist in der Apps-Leiste, unter software → suite-apps (starten, aktualisieren, Autostart, Icon), im Veröffentlichen-Fenster und bei den Update-Hinweisen eingetragen.

## 2.12.0 (2026-10-26)
- **Design wählbar**: In den Einstellungen gibt es die Designauswahl wie in notist (Automatisch + 9 Designs). Die Wahl gilt für alle -ist-Apps zugleich und wirkt sofort. Bei „Automatisch“ (Desktop-Farben) kannst du zwischen **Dunkel** und **Hell** umschalten.

## 2.11.4 (2026-10-25)
- **Windows**: Schlägt die Installation einer App fehl, steht der Grund in der Meldung und im Log
  (`<app>-install.log` im Benutzerordner).

## 2.11.3 (2026-10-25)
- **Private Apps ohne `gh` installieren**: Bei „kein zugriff aufs repo“ fragt der Knopf jetzt nach einem GitHub-Token
  (Lesezugriff), und das Installieren/Aktualisieren nutzt den gespeicherten Token (vorher ging nur `gh auth login`).

## 2.11.2 (2026-10-25)
- **Apps-Leiste: Rechtsklick auf eine App** – „dateipfad öffnen“ (Programmordner im Dateimanager) und
  „deinstallieren“ (mit Rückfrage; Programm in den Papierkorb, eigene Daten bleiben).

## 2.11.1 (2026-10-25)
- **Windows**: Speichern brach bei Zeichen wie „☑“ mit einem Zeichensatz-Fehler ab; Textdateien sind dort jetzt UTF-8.
- **Windows**: Der Glas-Schalter funktioniert dort wieder (nur die Unterlage, die das Einfrieren auslöste, bleibt aus).
- **Windows**: Die Apps-Leiste zeigt jetzt alle Suite-Apps und lässt sie herunterladen. Private Repos gehen mit
  einem GitHub-Token (Lesezugriff): schlägt der Download mit „kein Zugriff“ fehl, fragt der Knopf danach.
  Apps ohne Windows-Installer landen als Quelltext in Downloads.

## 2.11.0 (2026-10-25)
- **scourge-pdf – der schlanke PDF-Editor**: PDFs öffnen jetzt in einem eigenen, sofort startenden Programm
  (`scourge-pdf`, eigener Prozess und Menü-Eintrag, wartet im Hintergrund). Aus filist, per `scourge datei.pdf` und
  über die Kachel „Öffnen“ landen PDFs dort. Es speichert automatisch, Schließen (Super+C) sichert und schließt alle
  Tabs. Im vollen Scourge zeigt ein PDF nur noch die Analyse mit Leseansicht und dem Knopf „in scourge-pdf
  bearbeiten“.
- **PDF-Editor im Suite-Look**: durchsichtiger Hintergrund (Glas), Schrift und Tabs wie in Scourge, Popups („zu
  Seite springen“, „eigene Farbe“ mit Reglern und Vorschlägen), kleinere Schrift-/Größenfelder; die erste Kachel der
  Werkzeuge ist jetzt „text schreiben“, danach „text auswählen“.
- **PDF-Editor**: Zoom mit zwei Fingern (Pinch), Zu-Seite-springen (Klick auf die Seitenzahl oder Strg+G), eigene
  Markierfarben (Knopf „+“, Rechtsklick entfernt eine Farbe) und ein eindeutigeres Symbol für „auswählen“ (Pfeil
  statt Textcursor, keine Verwechslung mit „Text“).
- **Öffnen**: Neue erste Kachel unter misc, dieselbe Funktion wie der Knopf „öffnen“ oben und Strg+O (alles andere, z. B. Office,
  geht in die Dateiprüfung; die gibt es auch als Kachel „Datei prüfen“). Bilder gehen im Vollbild auf (← → blättert durch den Ordner), Videos und
  Musik spielen mit Zeitleiste (Zehntelsekunden, Zeit unter dem Mauszeiger), Wiederholen (standardmäßig an),
  Lautstärke und Leertaste; Esc/Doppelklick beendet das Vollbild. Die Musik-Anzeige in der Dateiprüfung hat dieselbe
  Leiste – der Name steht nicht mehr über dem Play-Knopf.
- **Video schneiden mit mehreren Spuren**: Videos und Musik liegen als Stücke auf Spuren (wie in DaVinci Resolve).
  Werkzeug „Verschieben“ (V) zieht Stücke – auch auf andere Spuren, um sie zu überlagern (Musik unter Gameplay) –
  und kürzt an den Kanten; „Schneiden“ (C) teilt per Klick. Magnetisch (ein/aus) rastet an Kanten und am Abspielkopf
  ein, beim Entfernen schließt sich die Lücke (ein/aus). Die Vorschau spielt alle Spuren zugleich, der Export mischt
  den Ton und legt das Bild der obersten Spur über Schwarz. Zeitleistenhöhe am Griff ziehen (jetzt flüssig),
  Leertaste, Wiederholen. Beim Verlassen fragt Scourge, ob der Schnitt zwischengespeichert werden soll (Karte
  „Zwischenstand“ beim nächsten Öffnen).
- **Einstellungen oben rechts (Zahnrad)** öffnen ein eigenes Fenster im Suite-Look: Glas-Design, im Hintergrund
  weiterlaufen, Autostart, alle Tabs schließen, komplett beenden, Version und Update-Suche. **Schließen (Super+C, ✕,
  Strg+Q) schließt jetzt alle Tabs** (ungespeicherte PDFs werden vorher gesichert).
- **Suche auf der Startseite** (einfach lostippen oder Strg+F): findet Werkzeuge, Einstellungen und Autostart. Die
  Startseite rutscht beim Öffnen einer Kachel nicht mehr nach unten, die 2-Finger-Animation passt dadurch exakt –
  und der Hyprland-Kachel-Absturz (Fehler beim Aufräumen der Wisch-Ansicht) ist behoben.
- **2 Finger auch vorwärts**: Nach dem Zurück-Wischen bringt die Gegenrichtung zur verlassenen Seite zurück.
- **System & Terminal-Visuals**: Bildschirm, Ton und Funk sind eine Kachel. Hyprland-Kachel, Eingabe, Cursor und
  Waybar erscheinen nur, wo Hyprland eingerichtet ist. Terminal-Visuals: der erste Eintrag ist nicht mehr markiert,
  fehlende Programme haben einen „installieren“-Knopf (öffnet ein Terminal mit dem passenden Befehl), Visuals
  starten im Vollbild.
- **Regler zurücksetzen**: Doppelklick auf den Titel eines Reglers (z. B. bei ASCII, Verlauf, Komprimieren) setzt
  ihn auf den Ausgangswert. **Umschalt-Knöpfe** („Ton behalten“ …) zeigen den Klick sofort, auch unter dem
  Mauszeiger.
- **Update-Knopf**: Neben der Versionsnummer steht „󰑐“ – Klick sucht sofort nach einem Update. Gibt es eine neuere
  Version, wird daraus „󰚰 update“; ein Klick lädt und installiert sie (Linux und Windows), danach heißt er „󰑓 neu starten“.
- **Öffentliche Ausgabe**: Die Kachel „Suite-Apps“ entfällt; Standard-Apps, Terminal-Visuals und Hyprland bleiben.

## 2.10.0 (2026-10-24)
- **linguist in der Suite**: Der neue Übersetzer steht in der Apps-Leiste, unter „software“ (Installieren, Updates,
  Neustart, Einstellungen), bei den Suite-Icons und in der Veröffentlichen-Liste. Maus in die untere rechte
  Bildschirmecke → Übersetzer-Karte (Hover, in den linguist-Einstellungen einschaltbar). Super+T öffnet das Fenster,
  Super+Umschalt+T übersetzt den markierten Text. Der Knopf „übersetzer“ in notist und mailist zeigt dann an, ob
  Hover an ist.

## 2.9.0 (2026-10-22)
- **Apps installieren mit einem Klick**: In der Apps-Leiste links hat jede App, die fehlt, rechts einen kleinen
  Knopf 󰇚. scourge lädt sie dann von GitHub und installiert sie im Hintergrund (Fortschritt steht unter dem
  Namen). Fehlen Systempakete, öffnet ein zweiter Klick die Installation im Terminal (dort fragt sie nach sudo).
- **Alte Namen werden erkannt**: Ist eine App noch unter einem früheren Namen installiert (wallpapaer, filewise,
  kalender, textwise, musicminus), steht „früher …“ darunter. Die Installation räumt den alten Menüeintrag, das
  alte Icon und den alten Hintergrunddienst weg, übernimmt z. B. das Stil-KI-Modell von wallpapaer und lässt den
  alten Befehl auf die neue App zeigen – eigene Tastenkürzel gehen also weiter. Deine Daten bleiben.
- **Updates für alle Apps an einer Stelle**: Unter den Apps steht „nach updates suchen“ bzw. **„updates
  installieren“** mit der Liste der Apps, für die es eine neue Version gibt. Ein Klick installiert alle
  nacheinander; Apps, die nur im Hintergrund laufen, starten danach gleich mit der neuen Version, bei offenen
  Fenstern zeigt der Knopf 󰑓 „neu starten“. Einzelne Updates gehen auch über den Knopf 󰚰 neben der App.

## 2.8.0 (2026-10-22)
- **Neu: Hyprland** (Startseite → software): alle Tastenkürzel aus der hyprland.lua verständlich beschrieben,
  nach Rubriken sortiert und durchsuchbar (z. B. „screenshot“ oder „Super+M“) – neue Kürzel erscheinen von
  selbst. Dazu Touchpad-Gesten, was beim Anmelden startet, Status (Version, Bildschirme, Konfig-Fehler) mit
  Knopf „neu laden“, nützliche hyprctl-Befehle zum Ausführen oder Kopieren und die wichtigen Dateien.
- **Tabs in schmalen Fenstern**: Die Reiter teilen sich jetzt die ganze Kopfzeile, das ✕ steht immer am rechten
  Rand des Reiters. Wird es eng, werden die Namen gekürzt; Pfeile gibt es erst bei sehr vielen Tabs. Vorher
  verschwanden Reiter, und der letzte wurde mit dem ✕ in der Mitte in die Breite gezogen.
- **Eigene Icons laden schneller**: scourge legt sie jetzt zusätzlich als kleine Bilder (16–512 px) ins
  Icon-Theme und verkleinert eingebettete Riesenbilder in der SVG (8 MB → 0,3 MB). Der Starter (Super+R) und die
  Taskleiste zeigen sie dadurch sofort.
- **Apps-Leiste links**: Eigene Icons erscheinen in derselben Größe wie die anderen Symbole statt riesig.

## 2.7.0 (2026-10-20)
- **Suite-Apps verwalten** (Startseite → software → Suite-Apps): Jede App zeigt jetzt, ob sie läuft, seit wann,
  wie viel Arbeitsspeicher sie braucht und ob ein Fenster offen ist. Dazu Knöpfe zum **Neustarten** und
  **Beenden** (auch den unsichtbaren Hintergrund-Prozess), das **Protokoll** der letzten Ausgaben zur Fehlersuche
  und **Cache leeren** (Vorschaubilder und Zwischendateien, gesicherte PDF-Originale bleiben). Ist ein Fenster
  der App offen, fragt scourge vor dem Beenden einmal nach.
- Der Knopf „ordner öffnen“ bei den eigenen Icons ist weg – „icon wählen“ bei der App macht dasselbe direkter.

## 2.6.1 (2026-10-20)
- **Windows: kein Glas-Effekt mehr.** Der Knopf „durchsichtig“ ließ scourge unter Windows einfrieren, und weil
  die Einstellung gespeichert blieb, half auch Neuinstallieren nicht. Unter Windows ist der Knopf jetzt weg,
  Fenster sind immer undurchsichtig, und eine alte Einstellung wird ignoriert.

## 2.6.0 (2026-10-20)
- **Neu: Bilder komprimieren** (Startseite → misc): viele Bilder auf einmal kleiner machen – Bilder wählen,
  Ordner wählen oder hineinziehen. Wahlweise nach Qualität oder mit Zielgröße je Bild (z. B. „höchstens 500 KB“),
  dazu Format wechseln (JPEG, WebP, AVIF, PNG), auf eine längste Seite verkleinern und Metadaten (GPS, Kamera,
  Datum) entfernen. PNGs werden auf Wunsch mit weniger Farben gespeichert, oft 60–80 % kleiner. Eine Vorschau
  zeigt das Ergebnis und die neue Größe, bevor du etwas speicherst. Originale bleiben unverändert, die neuen
  Dateien heißen `…-klein`.
- **Farben nach Wallpaper-Wechsel**: scourge blieb manchmal in den alten Farben hängen (Knöpfe, Regler, der
  Chip oben links), sobald einmal das Changelog-Fenster offen gewesen war. Behoben.

## 2.5.1 (2026-10-20)
- **Neues Zurück-Wischen im -ist-Design**: Beim Wischen mit zwei Fingern schiebt sich die vorige Seite als Rahmen vom Rand herein – mit einem echten Bild davon und ihrem Namen im Chip. Ist der Rahmen durchgezogen, führt Loslassen zurück, und die Seite klappt über das ganze Fenster auf.
- Nach dem Zurück-Wischen springt die Seite nicht mehr ein Stück nach oben (der erste Millimeter der Geste scrollte noch mit und lief nach).

## 2.5.0 (2026-10-20)
- **Zwei Finger nach rechts wischen** (oder Maustaste „zurück“) geht eine Ebene zurück, wie in filist.
- **Wallpaper-Wechsel (Super+W)**: scourge übernimmt die neuen Farben jetzt zuverlässig überall, auch in
  selbst gezeichneten Teilen wie Kartentiteln, und auch wenn scourge gerade im Hintergrund wartet.
- **Terminal-Visuals**: `istfx`-Effekte wechseln beim Wallpaper-Wechsel live die Farben, statt bei den alten
  zu bleiben. „starten“ funktioniert jetzt immer – vorher schloss sich das Terminal sofort, wenn scourge beim
  Anmelden im Hintergrund gestartet war. Schlägt ein Befehl fehl, bleibt das Fenster mit der Meldung offen.

## 2.4.0 (2026-10-20)
- **Neue Rubrik „software“** auf der Startseite:
  - **Standard-Apps**: Browser, Dateimanager, PDF, Bilder, Videos, Musik, Text, Word, LaTeX, Archive, E-Mail-Links –
    je eine Auswahlliste, gilt sofort systemweit.
  - **Suite-Apps**: notist, filist, musicalist, datist, wallist und scourge mit Version, Tastenkürzel, Ordner, wofür
    sie Standard sind, „öffnen“ und „einstellungen“ (springt direkt in die Einstellungen der App) und Schalter fürs
    Vorladen beim Anmelden.
  - **Eigene Icons**: <app>.svg oder .png in ~/.config/ist-icons legen oder „icon wählen“ – scourge schreibt es als
    App-Symbol ins System (Starter, Taskleiste, Apps-Leiste) und setzt es nach Updates erneut. „icon zurücksetzen“
    holt das Original zurück, dein Entwurf bleibt in .alt/.
  - **Terminal-Visuals**: neuer Befehl `istfx` mit matrix, fire, stars, donut, plasma, life, clock, rain und fetch –
    immer in den Farben des aktuellen Hintergrunds. Dazu cbonsai, pipes.sh, cava, btop & Co. mit Start- und
    Kopierknopf.
- **PDF per Doppelklick** (z. B. aus filist) öffnet direkt im Vollbild als Arbeitsfläche; Esc/F11 beendet beides.
- Die Apps-Leiste schließt jetzt auch, wenn die Maus über den linken Rand aus dem Fenster fährt.
- **Version oben rechts** wie bei den anderen Apps – Klick zeigt den Changelog, nach einem Update hervorgehoben.

## 2.3.0 (2026-10-20)
- **PDF-Editor speichert automatisch** direkt in die geöffnete Datei – kein Strg+S und kein „Speichern unter“ mehr
  nötig, es entstehen keine Kopien. Vor dem ersten Überschreiben wird das Original einmal nach
  ~/.cache/scourge/originale gesichert (30 Tage). Beim Schließen eines Tabs wird ohne Rückfrage gespeichert.

## 2.2.0 (2026-10-19)
- **Changelog**: Apps-Leiste → „changelog“ zeigt, was sich in jeder Version geändert hat. Nach einem Update
  meldet die Statuszeile einmal, dass es Neues gibt.
- Apps-Leiste: **wallpapaer** (Hintergründe für Super+W) ist jetzt mit verlinkt.
- **Speicherleck behoben**: Geschlossene Tabs blieben samt Bildern, PDFs und Videos im Speicher (rund 40 MB pro
  Tab, im Hintergrundmodus wuchs scourge so über Stunden). Jetzt wird alles freigegeben und an das System zurückgegeben.

## 2.1.0 (2026-10-18)
- **PDF-Editor**: Textmarker, Unterstreichen, Durchstreichen, Freitext direkt auf der Seite (Schrift, Größe und
  Farbe live), Freihand, Rechtecke, Notizen, Radierer, Rückgängig/Wiederholen, Speichern mit Strg+S.
- PDF-Arbeitsfläche (F11 oder 󰊓): blendet Tabs, Infospalte und Statuszeile aus.
- **Hintergrundmodus**: ✕ / Strg+Q blendet nur aus, Tabs bleiben offen; `scourge --daemon` lädt beim Anmelden
  vor, der nächste Aufruf ist sofort da. Ein hängender Hintergrundprozess wird erkannt und neu gestartet.
- **Apps-Leiste** links (Maus an den Fensterrand oder Klick auf „scourge“, anheftbar): startet notist, filist,
  musicalist und datist.
- Neue Seiten unter System & Hardware: **Cursor** (Farbe, Form, Warte-Animation, Ausblenden) und **Waybar**
  (Status, Neustart, letzte Abstürze). Maus/Tastatur-Einstellungen wirken jetzt sofort.
- Dateien auf **Netzlaufwerken** (SMB/NFS) öffnen richtig, statt als „PDF (geschützt)“ zu erscheinen.
- Schnelleres Öffnen von Bildern, PDFs und 4K-Videos.
- Installer: fehlende Pakete werden übersprungen statt abzubrechen; poppler-utils, qpdf, notify-send und pactl
  werden mitinstalliert; Windows-Installer; Startgröße passt auf kleine Bildschirme.

## 2.0.0 (2026-10-18)
- **Suite-Look** wie datist/musicalist: Marken-Chip, Tabs mit Nummern (Alt+1–9), Statuszeile mit Tastenhinweisen,
  Kästen mit Titel im Rahmen.
- Eigene Symbolschrift mitgeliefert – Symbole erscheinen auch ohne Nerd Font.
- Fenster lässt sich sauber bis auf halbe Bildschirmbreite verkleinern.

## 1.x (bis 2026-10-17)
- Datei-Analyse mit Metadaten, Bildschirmaufnahme, Video-Schnitt, Meme-Editor.
- Verlauf & ASCII-Studio, Server-Check (Ping, Ports, Route), System-Einstellungen (Bildschirm, Ton, Eingabe, Funk).
