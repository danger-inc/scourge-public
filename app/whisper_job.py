# Spracherkennung für Scourge-Untertitel. Läuft mit der eigenen Python-Umgebung (~/.local/share/scourge-whisper/venv),
# damit faster-whisper Scourge selbst nicht berührt. Aufruf: whisper_job.py <ton.wav> <ausgabe.json> <sprache|auto> <modell>
# Ausgabe: Fortschritt als „P <sekunden> <gesamt>“ auf stdout, am Ende JSON {language, words: [[start, ende, wort], …]}.
# Der Ton wird mit ffmpeg dekodiert (PyAV in faster-whisper passt nicht immer zur installierten Version).
import json
import subprocess
import sys

import numpy as np
from faster_whisper import WhisperModel


def main():
    wav, out, lang, model = sys.argv[1:5]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(raw, np.float32)
    total = len(audio) / 16000
    print(f"P 0 {total:.2f}", flush=True)
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, info = m.transcribe(audio, language=None if lang == "auto" else lang, word_timestamps=True,
                              vad_filter=True, condition_on_previous_text=False)
    words = []
    for s in segs:
        for w in s.words or []:
            t = w.word.strip()
            if t:
                words.append([round(w.start, 3), round(w.end, 3), t])
        print(f"P {s.end:.2f} {total:.2f}", flush=True)
    with open(out + ".part", "w") as f:
        json.dump({"language": info.language, "words": words}, f, ensure_ascii=False)
    import os
    os.replace(out + ".part", out)
    print("FERTIG", flush=True)


if __name__ == "__main__":
    main()
