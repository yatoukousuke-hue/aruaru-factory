"""あるあるショートをまとめて、横長の「総集編」（10分前後）を作る

・ショートの広告収入は低いので、横長の総集編で収益と総再生時間（収益化の条件）を稼ぐ
・自分たちのオリジナル動画をまとめたものなので「再利用コンテンツ」には当たらない
・チャプター（目次）つきの概要欄とサムネも作る

使い方：
  python aruaru/compile.py           # config の曜日・本数の条件を満たしたら作る（毎朝 daily.sh から）
  python aruaru/compile.py --force   # 条件に関係なく今たまっている分で作る
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from aruaru import INK, PALETTES, font, make_background, text_sticker, wrap_chars, parse_emph  # noqa: E402
from character import build_all  # noqa: E402
from common import load_config  # noqa: E402

LW, LH = 1920, 1080


def panel(bg_v, title, tip, ep, chara_dir, cast):
    """左右に情報、まん中を空けた横長の台紙"""
    im = bg_v.resize((LW, int(bg_v.height * LW / bg_v.width))).crop((0, 300, LW, 300 + LH)).convert("RGB")
    d = ImageDraw.Draw(im)
    cw = 640                                            # まん中（縦動画）の幅
    x0 = (LW - cw) // 2
    d.rectangle([x0 - 10, 0, x0 + cw + 10, LH], fill=INK)
    # 左：第N話＋タイトル
    ep_img = text_sticker(f"第{ep}話", size=70, max_w=520, color=(255, 245, 120))
    im.paste(ep_img, (x0 // 2 - ep_img.width // 2, 70), ep_img)
    f = font(58)
    lines = wrap_chars(parse_emph(title.replace("【", "").replace("】", "\n").split("\n")[-1]), f, x0 - 90)[:4]
    y = 260
    for ln in lines:
        s = "".join(c for c, _ in ln)
        d.text((x0 // 2, y), s, font=f, fill="white", anchor="mm", stroke_width=9, stroke_fill=INK)
        y += 80
    # 右：ひとこと対策
    rx = x0 + cw + (LW - x0 - cw) // 2
    t_img = text_sticker("ひとこと対策", size=54, max_w=500, color=(120, 230, 160))
    im.paste(t_img, (rx - t_img.width // 2, 70), t_img)
    tf = font(48)
    y = 230
    for ln in wrap_chars(parse_emph(tip), tf, LW - x0 - cw - 110)[:4]:
        d.text((rx, y), "".join(c for c, _ in ln), font=tf, fill="white", anchor="mm", stroke_width=8, stroke_fill=INK)
        y += 66
    # 下：キャラ
    for i, (who, face) in enumerate(cast):
        c = Image.open(chara_dir / f"{who}_{face}.png").convert("RGBA")
        c = c.resize((int(c.width * .5), int(c.height * .5)))
        x = (x0 // 2 if i == 0 else rx) - c.width // 2
        im.paste(c, (x, LH - c.height + 20), c)
    return im


def opening(bg_v, vol, chara_dir):
    im = bg_v.resize((LW, int(bg_v.height * LW / bg_v.width))).crop((0, 300, LW, 300 + LH)).convert("RGB")
    t = text_sticker("中高生あるある", size=120, max_w=1500, color=(255, 255, 255))
    im.paste(t, (LW // 2 - t.width // 2, 110), t)
    v = text_sticker(f"＊総集編＊ vol.{vol}", size=110, max_w=1500, color=(255, 245, 120))
    im.paste(v, (LW // 2 - v.width // 2, 330), v)
    for i, (who, face) in enumerate((("keshi", "happy"), ("penta", "happy"), ("kami", "smug"))):
        c = Image.open(chara_dir / f"{who}_{face}.png").convert("RGBA")
        c = c.resize((int(c.width * .55), int(c.height * .55)))
        im.paste(c, (int(LW * (.25 + .25 * i)) - c.width // 2, LH - c.height + 30), c)
    return im


def fmt(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    ccfg = ((cfg.get("aruaru") or {}).get("compile") or {})
    if not a.force and (not ccfg.get("enabled", True) or dt.date.today().weekday() != ccfg.get("weekday", 6)):
        return
    done_path = cfg["work_dir"] / "aruaru_compiled.json"
    done = json.loads(done_path.read_text(encoding="utf-8")) if done_path.exists() else {"vol": 0, "used": []}
    root = cfg["output_dir"] / "あるある"
    eps = [p for p in sorted(root.glob("*/あるある.mp4")) if str(p.parent.name) not in done["used"]]
    if len(eps) < (1 if a.force else ccfg.get("min_videos", 12)):
        print(f"総集編：まだ {len(eps)} 本なので作りません")
        return

    vol = done["vol"] + 1
    work = cfg["work_dir"] / "aruaru" / f"compile_{vol}"
    work.mkdir(parents=True, exist_ok=True)
    chara_dir = cfg["work_dir"] / "aruaru" / "chara_v2"
    if not (chara_dir / "kami_smug.png").exists():
        build_all(chara_dir)
    bg_v, _ = make_background(PALETTES[vol % len(PALETTES)], vol)

    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    parts, chapters, credits, clock = [], [], set(), 0.0

    op = work / "op.png"
    opening(bg_v, vol, chara_dir).save(op)
    op_mp4 = work / "op.mp4"
    se = cfg["work_dir"] / "se" / "kira.wav"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-t", "3", "-i", str(op),
                    *(["-i", str(se)] if se.exists() else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]),
                    "-filter_complex", "[1:a]apad,atrim=0:3[a]", "-map", "0:v", "-map", "[a]", "-t", "3", *enc,
                    str(op_mp4)], check=True)
    parts.append(op_mp4)
    chapters.append(f"0:00 オープニング")
    clock += 3

    for i, mp4 in enumerate(eps, 1):
        meta = {}
        sj = mp4.parent / "台本.json"
        if sj.exists():
            meta = json.loads(sj.read_text(encoding="utf-8"))
        title = meta.get("title", f"あるある その{i}")
        desc = (mp4.parent / "あるある_概要欄.txt")
        if desc.exists():
            for line in desc.read_text(encoding="utf-8").splitlines():
                if line.startswith(("音声：", "BGM：")):
                    credits.add(line)
        png = work / f"p{i}.png"
        panel(bg_v, title, meta.get("tip", ""), i, chara_dir,
              [("penta", "happy" if i % 2 else "smug"), ("kami" if i % 3 else "keshi", "smug")]).save(png)
        out = work / f"e{i:02d}.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", str(png),
                        "-i", str(mp4), "-filter_complex",
                        "[1:v]scale=-2:1080[v];[0:v][v]overlay=(W-w)/2:0:shortest=1[o]",
                        "-map", "[o]", "-map", "1:a", *enc, str(out)], check=True)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(out)], capture_output=True, text=True).stdout.strip() or 0)
        chapters.append(f"{fmt(clock)} 第{i}話 {title}")
        clock += dur
        parts.append(out)

    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    out_dir = cfg["output_dir"] / "あるある総集編" / f"vol{vol:02d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"総集編vol{vol}.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(final)], check=True)
    opening(bg_v, vol, chara_dir).resize((1280, 720)).save(out_dir / "サムネ.jpg", quality=90)

    title = f"【総集編vol.{vol}】中高生あるある{len(eps)}連発！テスト前・授業・宿題…ぜんぶわかる"
    desc = (f"{title}\n\nえんぴつのペンタ、消しゴムのケシ、テスト用紙のカミの「あるある」を一気に見られる総集編！\n"
            "あなたが一番わかる〜！ってなったのは第何話？コメントで教えてね。\n\n"
            "■目次\n" + "\n".join(chapters) + "\n\n" + "\n".join(sorted(credits)) +
            "\n\n#勉強あるある #学生あるある #中学生 #高校生")
    (out_dir / "総集編_概要欄.txt").write_text(f"【タイトル】\n{title}\n\n【概要欄】\n{desc}", encoding="utf-8")
    done["vol"] = vol
    done["used"] += [p.parent.name for p in eps]
    done_path.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
    print(f"総集編 完成：{final}（{fmt(clock)}）")


if __name__ == "__main__":
    main()
