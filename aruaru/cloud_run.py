"""クラウド版あるある（Macを使わない）：台本ストックから1本つくり、自動チェックして公開用フォルダに出す

GitHub Actions で毎日動かす想定（.github/workflows/aruaru.yml）。手元でも動く：
  python aruaru/cloud_run.py --out out            # ストックの次の台本で1本
  python aruaru/cloud_run.py --out out --demo     # 見本の台本で1本（ストックを減らさない）

流れ：台本ストック（aruaru/stock/*.json）→ 声（VOICEVOX）→ 動画 → 自動チェック → 音量を −14 LUFS にそろえる
     → out/ に「動画・概要欄・meta.json」。チェックに落ちたら1回だけ作り直し、それでもだめなら出さない（終了コード1）
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import aruaru as A  # noqa: E402
from common import load_config  # noqa: E402

STOCK = HERE / "stock"
USED = STOCK / "_used.json"
JST = dt.timezone(dt.timedelta(hours=9))


def next_script():
    used = json.loads(USED.read_text(encoding="utf-8")) if USED.exists() else []
    for f in sorted(STOCK.glob("*.json")):
        if f.name.startswith("_") or f.name in used:
            continue
        return f, used
    return None, used


def ffprobe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def check(video, need_voice):
    """壊れた動画を出さないための自動チェック。問題のリストを返す（空ならOK）"""
    problems = []
    d = ffprobe_duration(video)
    if not 12 <= d <= 59:
        problems.append(f"長さが {d:.1f} 秒（12〜59秒の外）")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", "freezedetect=n=0.002:d=1.5",
                        "-map", "0:v", "-f", "null", "-"], capture_output=True, text=True)
    if "freeze_start" in r.stderr:
        problems.append("画面が1.5秒以上止まっている所がある")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-af", "silencedetect=n=-45dB:d=2.5",
                        "-map", "0:a", "-f", "null", "-"], capture_output=True, text=True)
    if "silence_start" in r.stderr:
        problems.append("2.5秒以上の無音がある")
    if need_voice and not any(v is not None for v in A.VOICE["speakers"].values()):
        problems.append("声（VOICEVOX）に接続できなかった")
    return problems


def loudnorm(src, dst):
    """YouTubeの基準（−14 LUFS）に音量をそろえる（2回測る方式）"""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        src.replace(dst)
        return None
    j = json.loads(m.group(0))
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-af", af,
                    "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(dst)], check=True)
    return float(j["input_i"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    cfg = load_config()
    cfg["work_dir"] = out / "_work"
    cfg["work_dir"].mkdir(exist_ok=True)
    acfg = cfg.get("aruaru", {}) or {}
    A.setup_voices(acfg)
    need_voice = bool((acfg.get("voicevox") or {}).get("enabled"))

    if a.demo:
        f, used, script = None, [], A.DEMO
    else:
        f, used = next_script()
        if f is None:
            print("台本ストックがありません。Claudeに「台本補充して」と頼んでください")
            sys.exit(1)
        script = json.loads(f.read_text(encoding="utf-8"))
    seed = len(used) + 7

    for attempt in range(2):
        tmp = out / "_tmp"
        final = A.make_video(cfg, script, tmp, seed=seed + attempt * 101)
        problems = check(final, need_voice)
        if not problems:
            break
        print(f"チェックNG（{attempt + 1}回目）：" + " / ".join(problems))
    else:
        (out / "NG.txt").write_text("\n".join(problems), encoding="utf-8")
        sys.exit(1)

    video = out / "aruaru.mp4"
    before = loudnorm(final, video)
    desc_full = (tmp / "あるある_概要欄.txt").read_text(encoding="utf-8")
    desc = desc_full.split("【概要欄】\n", 1)[-1]
    today = dt.datetime.now(JST)
    meta = {
        "tag": f"aruaru-{today:%Y%m%d}-{(f.stem if f else 'demo')}",
        "title": script["title"],
        "description": desc,
        "tags": [t.lstrip("#") for t in script.get("hashtags", [])],
        "topic": script.get("topic", ""),
        "duration": round(ffprobe_duration(video), 2),
        "loudness_before": before,
        "script_file": f.name if f else None,
        "made": today.isoformat(),
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "description.txt").write_text(desc, encoding="utf-8")
    if f is not None:
        used.append(f.name)
        USED.write_text(json.dumps(used, ensure_ascii=False, indent=1), encoding="utf-8")
    left = len([p for p in STOCK.glob("*.json") if not p.name.startswith("_")]) - len(used)
    print(f"完成：{video}（{meta['duration']}秒）／ストック残り {left} 本")
    if left <= 5:
        print("::warning::台本ストックが残り5本以下です。Claudeに「台本補充して」と頼んでください")


if __name__ == "__main__":
    main()
