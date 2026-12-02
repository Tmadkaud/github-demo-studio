"""Simulated skills/github-demo-video/tools/pron_check.py for dev/e2e_canvas.mjs: no Azure. Same arguments and same
output as the real tool for one term (three short silent WAVs, then the RESULT line read by the canvas)."""
import argparse
import json
import os
import struct


def silent_wav(path, seconds=0.2, rate=16000):
    data = b"\x00\x00" * int(seconds * rate)
    header = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
    with open(path, "wb") as f:
        f.write(header + b"data" + struct.pack("<I", len(data)) + data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="fr")
    ap.add_argument("--terms", nargs="*")
    ap.add_argument("--say")
    ap.add_argument("--save-audio")
    a = ap.parse_args()
    term = (a.terms or ["?"])[0]
    safe = "".join(c if c.isalnum() else "_" for c in term)
    row = {"term": term, "say": a.say}
    for i, name in enumerate(["plain", "native", "switch"] if a.say else ["plain", "switch"]):
        row[name] = {"en": 60 + 10 * i, "understood": name != "plain", "heard": f"Une phrase avec {term}."}
        if a.save_audio:
            os.makedirs(a.save_audio, exist_ok=True)
            silent_wav(os.path.join(a.save_audio, f"{a.lang}_{safe}_{name}.wav"))
    print("RESULT " + json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
