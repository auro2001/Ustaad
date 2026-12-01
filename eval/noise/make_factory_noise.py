"""Generate a loopable synthetic 'factory floor' noise WAV (no external assets, no licence issues).

    python eval/noise/make_factory_noise.py frontend/public/factory-noise.wav
Brown noise + motor hum harmonics + periodic metallic clanks + compressor hiss.
"""
import math
import random
import struct
import sys
import wave

RATE, SECONDS = 22050, 8
random.seed(7)


def main(path: str) -> None:
    n = RATE * SECONDS
    out, brown = [], 0.0
    clanks = [int(RATE * t) for t in (0.7, 2.3, 3.1, 4.9, 6.2, 7.4)]
    for i in range(n):
        t = i / RATE
        brown = max(-1.0, min(1.0, brown + random.uniform(-0.02, 0.02))) * 0.998
        hum = sum(math.sin(2 * math.pi * f * t) / k for k, f in enumerate((100, 200, 300, 450), 1)) * 0.12
        hiss = random.uniform(-1, 1) * 0.05 * (0.6 + 0.4 * math.sin(2 * math.pi * 0.25 * t))
        clank = 0.0
        for c in clanks:
            d = i - c
            if 0 <= d < RATE // 3:
                clank += math.sin(2 * math.pi * 1800 * d / RATE) * math.exp(-d / (RATE * 0.04)) * 0.35
        # fade the ends so the loop is seamless
        edge = min(1.0, i / 2000, (n - i) / 2000)
        out.append(max(-1.0, min(1.0, (brown * 0.6 + hum + hiss + clank) * (0.5 + 0.5 * edge))))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(s * 26000)) for s in out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "factory-noise.wav")
