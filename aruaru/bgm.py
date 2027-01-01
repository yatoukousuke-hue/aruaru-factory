"""BGM：bgm/ フォルダの曲を使う。なければプログラムでチップチューン風の曲を作る（権利の心配なし）

・YouTubeオーディオライブラリの曲は無料・収益化OK。ダウンロードして kirinuki/bgm/ に入れるだけ
  （「帰属表示が必要」な曲は、bgm/クレジット.txt に「ファイル名<TAB>表示文」で書くと概要欄に自動で入る）
・声が出ている間は、BGMの音量を自動で下げる（サイドチェーン）
"""
import random
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
BGM_DIR = Path(__file__).resolve().parent.parent / "bgm"

# 明るく軽快なコード進行（I-V-vi-IV など）
PROGRESSIONS = [[0, 7, 9, 5], [0, 5, 7, 5], [9, 5, 0, 7], [0, 9, 5, 7]]


def _square(freq, n, duty=0.5):
    t = np.arange(n) / SR
    return np.where((t * freq) % 1 < duty, 1.0, -1.0)


def _env(n, a=0.005, r=0.08):
    e = np.ones(n)
    ai, ri = int(a * SR), int(r * SR)
    e[:ai] = np.linspace(0, 1, ai)
    if ri < n:
        e[-ri:] = np.linspace(1, 0, ri)
    return e


BPMS = [128, 136, 144, 150]


def bpm_for(seed):
    """chiptune(seed) が使うテンポ（カットを拍にそろえるために先に知る）"""
    return random.Random(seed).choice(BPMS)


def has_library():
    return BGM_DIR.exists() and any(p.suffix.lower() in (".mp3", ".wav", ".m4a") for p in BGM_DIR.glob("*"))


def chiptune(out, seconds, seed):
    rnd = random.Random(seed)
    bpm = rnd.choice(BPMS)
    key = rnd.choice([0, 2, 3, 5, 7])          # 移調
    prog = rnd.choice(PROGRESSIONS)
    beat = 60 / bpm
    bar = int(beat * 4 * SR)
    total = int(seconds * SR) + bar
    mix = np.zeros(total)
    base = 261.63 * 2 ** (key / 12)            # C4 基準
    scale = [0, 2, 4, 7, 9, 12, 14, 16]        # ペンタトニック（明るい）
    melody = [rnd.choice(scale) for _ in range(16)]
    pos, b = 0, 0
    while pos < total:
        root = prog[b % len(prog)]
        # キック（4つ打ち）
        for k in range(4):
            s = pos + int(k * beat * SR)
            n = int(0.18 * SR)
            if s + n > total:
                break
            t = np.arange(n) / SR
            mix[s:s + n] += 0.9 * np.sin(2 * np.pi * (110 * np.exp(-t * 25) + 45) * t) * np.exp(-t * 18)
        # ハイハット（裏拍）
        for k in range(4):
            s = pos + int((k + .5) * beat * SR)
            n = int(0.04 * SR)
            if s + n > total:
                break
            mix[s:s + n] += 0.18 * np.random.default_rng(seed + b * 4 + k).uniform(-1, 1, n) * np.linspace(1, 0, n)
        # ベース（8分音符）
        f = base / 2 * 2 ** (root / 12)
        for k in range(8):
            s = pos + int(k * beat / 2 * SR)
            n = int(beat / 2 * SR * 0.9)
            if s + n > total:
                break
            mix[s:s + n] += 0.22 * _square(f * (2 if k % 2 else 1), n, 0.5) * _env(n)
        # メロディ（16分の跳ねるフレーズ・2小節に1回）
        if b % 2 == 0:
            for k in range(8):
                s = pos + int(k * beat / 2 * SR)
                n = int(beat / 2 * SR * 0.7)
                if s + n > total or (k in (3, 7) and rnd.random() < .5):
                    continue
                note = melody[(b * 4 + k) % 16]
                mix[s:s + n] += 0.13 * _square(base * 2 ** ((root + note) / 12), n, 0.25) * _env(n, r=0.05)
        pos += bar
        b += 1
    mix = mix[: int(seconds * SR)]
    mix /= max(1e-6, np.max(np.abs(mix))) / 0.8
    pcm = (np.repeat(mix[:, None], 2, axis=1) * 32767).astype(np.int16)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return out


def pick(work_dir, seconds, seed):
    """使うBGMのパスと、概要欄に入れるクレジット（なければ空）を返す"""
    files = sorted([p for p in BGM_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")]) if BGM_DIR.exists() else []
    if files:
        f = random.Random(seed).choice(files)
        credits = {}
        cf = BGM_DIR / "クレジット.txt"
        if cf.exists():
            for line in cf.read_text(encoding="utf-8").splitlines():
                if "\t" in line:
                    k, v = line.split("\t", 1)
                    credits[k.strip()] = v.strip()
        return f, credits.get(f.name, "")
    out = Path(work_dir) / f"bgm_{seed}.wav"
    if not out.exists():
        chiptune(out, seconds + 2, seed)
    return out, ""


def mix_into(video_in, bgm_path, video_out, volume=0.32):
    """動画の音（声＋効果音）に、声のときだけ下がるBGMを重ねる"""
    fc = (f"[1:a]volume={volume},aformat=sample_rates=48000:channel_layouts=stereo[b];"
          "[0:a]asplit=2[main][key];"
          "[b][key]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=300[duck];"
          "[main][duck]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[a]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_in),
                    "-stream_loop", "-1", "-i", str(bgm_path), "-filter_complex", fc,
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(video_out)], check=True)
    return video_out
