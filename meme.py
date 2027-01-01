"""ミーム風の演出（ズーム・ツッコミテロップ・効果音）

効果音は外部素材を使わず、ffmpegでその場で合成する（権利の心配がない）。
演出は「盛り上げ」のためだけに使い、発言の意味を変えたり、人を笑いものにしたりしない。
"""
import random
import subprocess
from pathlib import Path

# 効果音の合成レシピ（ffmpegのaevalsrc式）
SE_RECIPES = {
    # ドン：低い音がすっと消える
    "don": ("0.9*sin(2*PI*(70-30*t)*t)*exp(-6*t)", 0.6),
    # ポン：短い高めの音
    "pop": ("0.6*sin(2*PI*880*t)*exp(-25*t)+0.3*sin(2*PI*1320*t)*exp(-30*t)", 0.25),
    # キラーン：上がっていく音
    "kira": ("0.35*sin(2*PI*(1200+2600*t)*t)*exp(-3*t)", 0.7),
    # シュッ：ノイズが通り過ぎる音
    "whoosh": ("0.5*(random(0)-0.5)*sin(PI*t/0.35)", 0.35),
    # ボヨン：ジャンプ（ピッチが上下する）
    "boing": ("0.5*sin(2*PI*(220+180*sin(2*PI*9*t))*t)*exp(-5*t)", 0.45),
    # ヒュ〜ドロ：カミ登場（低くゆれる不気味な音）
    "horror": ("0.45*sin(2*PI*(110+8*sin(2*PI*5*t))*t)*exp(-1.6*t)+0.25*sin(2*PI*(116.5+8*sin(2*PI*5*t))*t)*exp(-1.6*t)", 1.1),
}
TSUKKOMI_COLORS = ["&H0000E6FF", "&H004BE1FF", "&H00FFD24B", "&H005AFF7D"]  # 黄・橙・水色・緑（ASSはBGR）


def ensure_se(work_dir):
    d = Path(work_dir) / "se"
    d.mkdir(parents=True, exist_ok=True)
    for name, (expr, dur) in SE_RECIPES.items():
        f = d / f"{name}.wav"
        if not f.exists():
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                            "-i", f"aevalsrc={expr}:s=48000:d={dur}", "-ac", "2", str(f)], check=True)
    return d


def effects_in(effects, start, end):
    """区間内の演出だけを、区間の先頭からの秒数に直して返す"""
    out = []
    for e in effects or []:
        try:
            t = float(e["t"]) - start
        except (KeyError, TypeError, ValueError):
            continue
        if 0.3 <= t <= (end - start) - 0.8:
            out.append({**e, "t": t})
    out.sort(key=lambda e: e["t"])
    # 詰まりすぎ防止：前の演出から1.5秒以上あける
    kept = []
    for e in out:
        if not kept or e["t"] - kept[-1]["t"] >= 1.5:
            kept.append(e)
    return kept


def ass_style(font, w, h):
    size = int(h * (0.075 if w > h else 0.055))
    return (f"Style: Tsukkomi,{font},{size},&H0000E6FF,&H0000E6FF,&H00000000,&H00000000,1,0,0,0,"
            f"100,100,0,0,1,{max(4, size // 9)},{max(2, size // 25)},5,40,40,0,1")


def ass_events(effects, w, h, ass_time):
    ev = []
    rnd = random.Random(42)
    for i, e in enumerate(effects):
        text = (e.get("text") or "").strip()
        if not text:
            continue
        x = int(w * rnd.uniform(0.32, 0.68))
        y = int(h * (rnd.uniform(0.22, 0.32) if w > h else rnd.uniform(0.30, 0.40)))
        rot = rnd.choice([-8, -5, 5, 8])
        col = TSUKKOMI_COLORS[i % len(TSUKKOMI_COLORS)]
        # 大きく出て→普通サイズに縮む「ポン」とした出方
        tag = (f"{{\\pos({x},{y})\\frz{rot}\\1c{col}\\fscx160\\fscy160"
               f"\\t(0,140,\\fscx100\\fscy100)\\fad(0,200)}}")
        ev.append(f"Dialogue: 2,{ass_time(e['t'])},{ass_time(e['t'] + 1.6)},Tsukkomi,,0,0,0,,{tag}{text[:16]}")
    return ev


def zoom_filter(effects, w, h, fps=30):
    """ズーム指定の区間だけ1.25倍に寄る（パッと寄るミーム風）。対象がなければ None"""
    wins = [(e["t"], e["t"] + 1.2) for e in effects if e.get("type") == "zoom"]
    if not wins:
        return None
    cond = "+".join(f"between(in_time,{a:.2f},{b:.2f})" for a, b in wins)
    return (f"zoompan=z='if({cond},1.25,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={w}x{h}:fps={fps}")


def audio_inputs_and_filter(effects, se_dir, first_input_index):
    """効果音の入力引数と、元の音声に重ねるフィルタを返す"""
    inputs, labels, parts = [], [], []
    idx = first_input_index
    for e in effects:
        se = e.get("se")
        f = Path(se_dir) / f"{se}.wav"
        if not se or not f.exists():
            continue
        inputs += ["-i", str(f)]
        ms = int(e["t"] * 1000)
        parts.append(f"[{idx}:a]adelay={ms}|{ms},volume=0.8[se{idx}]")
        labels.append(f"[se{idx}]")
        idx += 1
    if not labels:
        return [], None
    fc = ";".join(parts) + f";[0:a]{''.join(labels)}amix=inputs={len(labels) + 1}:normalize=0:duration=first[a]"
    return inputs, fc
