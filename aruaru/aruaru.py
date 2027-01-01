"""勉強・学生あるあるショート v3（中高生向け・テンポ重視）

使い方：
  python aruaru/aruaru.py            # config.yaml の aruaru.per_day 本つくる
  python aruaru/aruaru.py --demo     # 見本の台本で1本つくる（Claudeを使わない）
  python aruaru/aruaru.py -n 3       # 3本つくる

動画の型（ショートで伸びる作り）：
  ① フック0.9秒：一番おかしな場面＋「これ、わかる人いる？」  ② 1〜1.5秒の速いカット
  ③ カメラ演出（揺れ・ズーム・集中線・フラッシュ）、ポンと弾む文字、動く背景
  ④ ひとこと対策（役立つコツ）  ⑤ コメント誘導  ⑥ BGM（声のときは自動で下がる）
台本：5つの形式をローテーション／決めゼリフ／季節ネタ／中高生（13歳以上）向け
声：VOICEVOX（商用OK・クレジット必須→概要欄に自動）。Mac標準の say は規約上非商用向けなので使わない
"""
import argparse
import datetime as dt
import json
import math
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import bgm  # noqa: E402
import meme  # noqa: E402
from character import CHARAS, FACES, NAMES, build_all  # noqa: E402
from common import load_config  # noqa: E402

W, H, FPS = 1080, 1920, 30
GROUND = H - 360
FONTS = ["/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"]
# 彩度高めの配色（背景2色＋しま模様）
PALETTES = [((255, 214, 0), (255, 140, 0)), ((0, 200, 255), (40, 90, 255)), ((255, 90, 170), (190, 40, 220)),
            ((120, 230, 40), (0, 170, 110)), ((255, 120, 60), (230, 30, 80))]
STICKERS = [(255, 255, 255), (255, 245, 120), (255, 255, 255), (230, 255, 255)]
NAME_COLORS = {"penta": (235, 160, 20), "keshi": (60, 150, 200), "kami": (220, 60, 70)}
MOVES = ["idle", "bounce", "shake", "jump", "enter_left", "enter_right", "wobble", "pop"]
FXS = ["none", "shake", "zoom", "flash", "lines"]
EMPH = (255, 40, 60)
INK = (25, 20, 25)

FORMATS = {
    "aruaru": "「〇〇あるある」。1つのあるあるを、起承転結の短いドラマで見せる",
    "tokucho": "「〇〇な人の特徴」。特徴を3つ、カウントダウン（3→2→1）で紹介し、1位で一番笑わせる",
    "quiz": "「1秒で答えて！」クイズ。中高生の勉強ネタの引っかけ問題を出し、3・2・1のカウントのあと正解と解説",
    "sensei": "「先生あるある」。先生へのリスペクトは保ちつつ、授業中に起きる“あるある”を描く",
    "senshuken": "「〇〇選手権」。たとえば“宿題やってない言い訳選手権”。3つ出して最後に優勝を発表",
}
SEASON_HINT = {1: "冬休み明け・受験直前・寒さ", 2: "学年末テスト・バレンタイン・受験本番", 3: "春休み・学年の終わり",
               4: "新学期・クラス替え・自己紹介", 5: "GW明け・中間テスト", 6: "梅雨・体育祭・中間テスト",
               7: "期末テスト・夏休み前", 8: "夏休みの宿題・部活", 9: "夏休み明け・文化祭準備",
               10: "中間テスト・文化祭・衣替え", 11: "期末テスト前・寒くて布団から出られない",
               12: "期末テスト・冬休み・年末"}

PROMPT = """あなたは中高生（13〜18歳）に大人気のショート動画の台本作家です。
キモかわいいキャラたちの掛け合いで、25〜35秒のショート台本を1本作ってください。視聴者がつい友だちに送りたくなる面白さが最優先です。

今回の形式：{format_name} … {format_desc}
今日は{date}。この時期の中高生に刺さる話題（例：{season}）を優先してよい。

キャラクター（決めゼリフを1つ以上、自然に入れる）：
- penta（ペンタ）：えんぴつの中学生。主人公。調子に乗りやすく、すぐあわてる。決めゼリフ「よゆ〜よゆ〜」（たいてい余裕じゃない）
- keshi（ケシ）：消しゴム。のんびりツッコミ役。決めゼリフ「それ毎回言ってるやつ〜」
- kami（カミ）：テスト用紙のおばけ。テストや宿題の現実をつきつけに現れる。不気味。決めゼリフ「12点…フフフ…」

ルール：
- 中学・高校の生活が舞台（小学生向けにしない）。具体的で「わかる〜！」となる場面
- 誰かを傷つける・悪口・下品・危険行為をすすめる内容にしない。先生や親をバカにしない
- beats は7〜10個。1つのbeatは1〜1.5秒で読める量。テンポよく、ボケとツッコミを速く回す
  - text：画面上の大きな文字（12字以内）。いちばん強調したい語を＊で囲む（例「＊夜11時＊」）
  - speaker：話すキャラ、voice：セリフ（14字以内、話し言葉、勢いよく。説明しない）
  - cast：出るキャラ1〜3人。face は normal/happy/shock/panic/sad/smug
    move は idle/bounce/shake/jump/enter_left/enter_right/wobble/pop（初登場は enter_* か pop、驚きは jump か shake）
  - se：don/pop/kira/whoosh/none、fx：none/shake/zoom/flash/lines（驚き・オチは強めの演出）
- hook_index：いちばんおかしい beat の番号（0始まり）。冒頭でチラ見せする
- hook_text：冒頭に出す、テーマ専用の問いかけ（12字以内、＊強調＊つき。例「宿題、＊どこいった？＊」）。「わかる人いる？」のような使い回しの文は避ける
- tip：ひとこと対策（そのあるあるを防ぐ、本当に役立つ勉強のコツ。22字以内）
- cta：コメントしたくなる二択の質問（例「そうじ派？ガチ勉派？」20字以内）
- 次のテーマとは重ならないこと：{history}

JSONだけを出力：
{{"format":"{format_key}","title":"動画タイトル（28字以内、【{format_name}】で始め、続きが気になる言い方）","topic":"テーマを10字で",
  "hook_index":3,"hook_text":"…",
  "beats":[{{"text":"…","speaker":"penta","voice":"…","se":"pop","fx":"none",
             "cast":[{{"who":"penta","face":"normal","move":"enter_left"}}]}}],
  "tip":"…","cta":"…","hashtags":["#勉強あるある","#学生あるある","#中学生","#高校生"]}}
"""

DEMO = {
    "format": "aruaru",
    "title": "【あるある】テスト前日の“アレ”が止まらない",
    "topic": "テスト前のそうじ",
    "hook_index": 5,
    "beats": [
        {"text": "明日は＊テスト＊！", "speaker": "penta", "voice": "明日テスト！よゆ〜よゆ〜！", "se": "pop", "fx": "none",
         "cast": [{"who": "penta", "face": "happy", "move": "enter_left"}]},
        {"text": "…ん？", "speaker": "penta", "voice": "…ん？", "se": "don", "fx": "zoom",
         "cast": [{"who": "penta", "face": "shock", "move": "jump"}]},
        {"text": "机、＊きたなくない？＊", "speaker": "penta", "voice": "机きたなくない！？", "se": "don", "fx": "lines",
         "cast": [{"who": "penta", "face": "panic", "move": "shake"}]},
        {"text": "ちょっとだけ…", "speaker": "penta", "voice": "ちょっとだけ片づけよ", "se": "pop", "fx": "none",
         "cast": [{"who": "penta", "face": "smug", "move": "wobble"}, {"who": "keshi", "face": "normal", "move": "enter_right"}]},
        {"text": "それ＊毎回＊言ってる", "speaker": "keshi", "voice": "それ毎回言ってるやつ〜", "se": "pop", "fx": "none",
         "cast": [{"who": "penta", "face": "smug", "move": "wobble"}, {"who": "keshi", "face": "smug", "move": "bounce"}]},
        {"text": "＊夜11時＊", "speaker": "kami", "voice": "12点…フフフ…", "se": "whoosh", "fx": "flash",
         "cast": [{"who": "penta", "face": "panic", "move": "shake"}, {"who": "kami", "face": "smug", "move": "pop"},
                  {"who": "keshi", "face": "shock", "move": "jump"}]},
        {"text": "部屋だけ＊ピカピカ＊", "speaker": "penta", "voice": "部屋は満点なのに…", "se": "kira", "fx": "zoom",
         "cast": [{"who": "penta", "face": "sad", "move": "idle"}, {"who": "keshi", "face": "sad", "move": "idle"}]},
    ],
    "tip": "そうじはテスト後のごほうびにしよう",
    "cta": "そうじしちゃう派？ガチ勉派？",
    "hashtags": ["#勉強あるある", "#学生あるある", "#テスト前", "#中学生", "#高校生"],
}

VOICE = {"url": "http://127.0.0.1:50021", "speakers": {}, "speed": 1.2, "credits": {}}


# ---------- 文字 ----------
_FONT_CACHE = {}


def font(size):
    if size not in _FONT_CACHE:
        f = None
        for p in FONTS:
            if Path(p).exists():
                f = ImageFont.truetype(p, size)
                break
        _FONT_CACHE[size] = f or ImageFont.load_default()
    return _FONT_CACHE[size]


NO_HEAD = "、。，．？！?!…ー」』）)ぁぃぅぇぉっゃゅょ"


def parse_emph(text):
    """「＊強調＊」を (文字, 強調か) の並びにする"""
    out, on = [], False
    for ch in text:
        if ch in "＊*":
            on = not on
            continue
        out.append((ch, on))
    return out


def wrap_chars(chars, f, max_w):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lines, cur = [], []
    for ch, e in chars:
        w = d.textlength("".join(c for c, _ in cur) + ch, font=f)
        if w > max_w and cur and ch not in NO_HEAD:
            # 「？」「、」などの直後で切れるなら、そこで改行する（単語の途中で切らない）
            cut = max((k for k, (c, _) in enumerate(cur) if c in "、。？！?!…＝"), default=-1)
            if 0 <= cut < len(cur) - 1 and cut >= len(cur) // 3:
                lines.append(cur[:cut + 1])
                cur = cur[cut + 1:] + [(ch, e)]
            else:
                lines.append(cur)
                cur = [(ch, e)]
        else:
            cur.append((ch, e))
    return lines + [cur]


def text_sticker(text, size=104, max_w=W - 170, color=(255, 255, 255)):
    """太い縁取り文字＋傾いたステッカー台紙（RGBA画像）"""
    f = font(size)
    lines = wrap_chars(parse_emph(text), f, max_w)[:3]
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lh = int(size * 1.18)
    widths = [d0.textlength("".join(c for c, _ in ln), font=f) for ln in lines]
    bw, bh = int(max(widths) + 110), int(lh * len(lines) + 70)
    im = Image.new("RGBA", (bw + 40, bh + 40))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([28, 30, bw + 28, bh + 30], 44, fill=(0, 0, 0, 120))              # 影
    d.rounded_rectangle([14, 14, bw + 14, bh + 14], 44, fill=color, outline=INK, width=10)  # 台紙
    for i, ln in enumerate(lines):
        x = 14 + (bw - widths[i]) / 2
        y = 14 + 35 + i * lh
        for ch, e in ln:
            d.text((x, y), ch, font=f, fill=EMPH if e else INK, stroke_width=3, stroke_fill=EMPH if e else INK)
            x += d.textlength(ch, font=f)
    return im


def outline_text(text, size, fill=(255, 255, 255), stroke=INK, sw=10):
    f = font(size)
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    w = int(d0.textlength(text, font=f)) + sw * 2 + 10
    im = Image.new("RGBA", (w, int(size * 1.4) + sw * 2))
    ImageDraw.Draw(im).text((sw + 5, sw), text, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
    return im


def subtitle(sub, speaker):
    im = Image.new("RGBA", (W, 300))
    d = ImageDraw.Draw(im)
    if speaker in NAMES:
        d.rounded_rectangle([50, 0, 290, 76], 28, fill=NAME_COLORS[speaker], outline=INK, width=6)
        d.text((170, 38), NAMES[speaker], font=font(48), fill="white", anchor="mm")
    fs = font(64)
    chars = wrap_chars(parse_emph(sub), fs, W - 120)[:2]
    for i, ln in enumerate(chars):
        s = "".join(c for c, _ in ln)
        d.text((W / 2, 140 + i * 84), s, font=fs, fill="white", anchor="mm", stroke_width=10, stroke_fill=INK)
    return im


# ---------- 背景・演出 ----------
def make_background(pal, seed):
    """しま模様が流れる背景（1枚の長い画像を作り、毎コマずらして使う）"""
    top, bottom = pal
    period = 160
    base = Image.new("RGB", (W, H + period))
    d = ImageDraw.Draw(base)
    for y in range(H + period):
        t = min(1, y / H)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    stripes = Image.new("RGBA", (W * 2, (H + period) * 2))
    ds = ImageDraw.Draw(stripes)
    for x in range(-W * 2, W * 4, period):
        ds.polygon([(x, 0), (x + period // 2, 0), (x + period // 2 + W, (H + period) * 2), (x + W, (H + period) * 2)],
                   fill=(255, 255, 255, 46))
    stripes = stripes.crop((W // 2, 0, W // 2 + W, H + period))
    base.paste(stripes, (0, 0), stripes)
    # 床
    d = ImageDraw.Draw(base)
    floor_top = GROUND - 10
    for y in range(floor_top, H + period):
        d.line([(0, y), (W, y)], fill=tuple(max(0, int(c * .55)) for c in bottom))
    d.line([(0, floor_top), (W, floor_top)], fill=INK, width=8)
    return base, period


def speed_lines(seed):
    """集中線（2パターン：交互に出してチラつかせる）"""
    out = []
    for k in range(2):
        rnd = random.Random(seed * 10 + k)
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        cx, cy = W / 2, GROUND - 450
        for _ in range(90):
            a = rnd.uniform(0, 2 * math.pi)
            r0 = rnd.uniform(380, 520)
            wdt = rnd.uniform(.012, .03)
            p1 = (cx + r0 * math.cos(a - wdt), cy + r0 * math.sin(a - wdt))
            p2 = (cx + 2000 * math.cos(a), cy + 2000 * math.sin(a))
            p3 = (cx + r0 * math.cos(a + wdt), cy + r0 * math.sin(a + wdt))
            d.polygon([(cx + (r0 - 20) * math.cos(a), cy + (r0 - 20) * math.sin(a)), p1, p2, p3],
                      fill=(255, 255, 255, 170) if rnd.random() < .7 else (20, 20, 20, 130))
        out.append(im)
    return out


SNAP = {"beat": None}   # BGMの1拍の長さ（秒）。カットの切り替わりを拍の頭にそろえる


def snap(d):
    """長さを拍の倍数に切り上げる（音楽を時計にする）"""
    b = SNAP["beat"]
    if not b:
        return d
    return max(2 * b, math.ceil(d / b - 0.08) * b)


def spring(t, zeta=0.5, freq=3.2):
    """減衰ばね（0→1）。zeta=0.5 はキャラ（2回弾む）、0.8 はステッカー（1回）、1.0 は文字（ピタッ）"""
    if t <= 0:
        return 0.0
    w = 2 * math.pi * freq
    if zeta >= 1:
        return 1 - math.exp(-w * t) * (1 + w * t)
    wd = w * math.sqrt(1 - zeta * zeta)
    return 1 - math.exp(-zeta * w * t) * (math.cos(wd * t) + zeta / math.sqrt(1 - zeta * zeta) * math.sin(wd * t))


def ease_back(p):
    c = 1.70158
    p = min(1, max(0, p)) - 1
    return 1 + (c + 1) * p ** 3 + c * p ** 2


def pose(move, t, talking, phase):
    dx = dy = rot = 0.0
    sx = sy = 1.0
    dy += 9 * math.sin(2 * math.pi * (t * 1.6 + phase))
    if move == "bounce":
        p = (t * 2.4 + phase) % 1
        dy -= 120 * 4 * p * (1 - p)
        if p < .12 or p > .92:
            sx, sy = 1.14, .86
    elif move == "jump" and t < .6:
        p = t / .6
        dy -= 320 * 4 * p * (1 - p)
        if p > .88:
            sx, sy = 1.18, .82
    elif move == "shake":
        dx += 20 * math.sin(t * 60 + phase * 7)
    elif move == "wobble":
        rot = 11 * math.sin(t * 6 + phase * 3)
    elif move == "enter_left":
        dx -= (1 - spring(t, .5, 2.6)) * W
    elif move == "enter_right":
        dx += (1 - spring(t, .5, 2.6)) * W
    elif move == "pop" and t < .8:
        sx = sy = max(.05, spring(t, .5, 3.0))
    if talking:
        sy *= 1 + .045 * math.sin(t * 26)
        sx *= 1 - .025 * math.sin(t * 26)
    return dx, dy, sx, sy, rot


def layout(n):
    return {1: ([.5], 1.18), 2: ([.28, .73], 1.0), 3: ([.17, .5, .83], .8)}[min(3, max(1, n))]


def camera(frame, fx, t, rnd, focus=None):
    """画面全体の揺れ・ズーム。focus=(x割合, 倍率) で話し手に寄る（カットの頭でグッと寄る）"""
    z, ox, oy = 1.0, 0, 0
    if focus:
        fz = 1 + (focus[1] - 1) * min(1.0, spring(t, .8, 4.0))
        z = fz
        ox = (focus[0] - .5) * W * (1 - 1 / fz) * 1.2
    if fx == "zoom":
        z = max(z, 1 + .14 * min(1, t / .1))
    elif fx in ("shake", "flash", "lines") and t < .45:
        amp = 26 * (1 - t / .45)
        ox, oy = rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)
        z = 1.04
    if z == 1.0 and ox == 0 and oy == 0:
        return frame
    cw, ch = W / z, H / z
    x0 = min(max(0, (W - cw) / 2 + ox), W - cw) if focus else (W - cw) / 2 + ox
    y0 = (H - ch) / 2 + oy + ((H - ch) * .28 if focus else -(H - ch) * .1)
    return frame.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR)


# ---------- 声 ----------
def find_speaker(name, style="ノーマル"):
    import urllib.request
    try:
        with urllib.request.urlopen(f"{VOICE['url']}/speakers", timeout=10) as r:
            speakers = json.loads(r.read())
    except Exception:
        return None
    for sp in speakers:
        if sp["name"] == name:
            for st in sp["styles"]:
                if st["name"] == style:
                    return st["id"]
            return sp["styles"][0]["id"]
    print(f"VOICEVOXに「{name}」が見つかりません")
    return None


def voice(text, who, out, face="normal"):
    import urllib.parse
    import urllib.request
    sid = (VOICE.get("face_ids", {}).get(who) or {}).get(face) or VOICE["speakers"].get(who)
    if sid is None or not text:
        return None
    try:
        q = urllib.parse.urlencode({"text": text.replace("＊", ""), "speaker": sid})
        with urllib.request.urlopen(urllib.request.Request(f"{VOICE['url']}/audio_query?{q}", method="POST"),
                                    timeout=30) as r:
            query = json.loads(r.read())
        query["speedScale"] = VOICE["speed"]
        query["intonationScale"] = VOICE.get("intonation", 1.25)
        query["prePhonemeLength"] = 0.05
        query["postPhonemeLength"] = 0.05
        req = urllib.request.Request(f"{VOICE['url']}/synthesis?speaker={sid}", data=json.dumps(query).encode(),
                                     method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = out.with_suffix(".raw.wav")
            raw.write_bytes(r.read())
    except Exception:
        return None
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
                    "-ar", "48000", "-ac", "2", str(out)], check=True)
    return out


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


# ---------- 1カットを動画にする ----------
class Scene:
    def __init__(self, cast, speaker, top=None, sub=None, fx="none", overlay=None, talk=True, closeup=False, dark=False):
        self.cast, self.speaker, self.top, self.sub, self.fx = cast, speaker, top, sub, fx
        self.overlay, self.talk, self.closeup, self.dark = overlay, talk, closeup, dark


def render(scene, ctx, dur, audio_files, out, seed):
    dur = snap(dur)
    bg = ctx["bg_dark"] if scene.dark else ctx["bg"]
    period, lines, sprites = ctx["period"], ctx["lines"], ctx["sprites"]
    xs, base = layout(len(scene.cast))
    focus = None
    if scene.closeup and scene.speaker and len(scene.cast) >= 2:
        k = next((i for i, c in enumerate(scene.cast) if c["who"] == scene.speaker), None)
        if k is not None:
            focus = (xs[k], 1.22)
    rnd = random.Random(seed)
    phases = [rnd.random() for _ in scene.cast]
    imgs = []
    for c in scene.cast:
        im = sprites[(c["who"], c["face"])]
        imgs.append(im.resize((int(im.width * base), int(im.height * base)), Image.BICUBIC))
    order = sorted(range(len(scene.cast)), key=lambda i: scene.cast[i]["who"] == scene.speaker)
    talk_until = dur - .25

    audio_in, labels = [], []
    for i, a in enumerate([a for a in audio_files if a]):
        audio_in += ["-i", str(a)]
        labels.append(f"[{i + 1}:a]")
    if labels:
        fc = f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,apad,atrim=0:{dur:.2f}[a]"
        amap = ["-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
    else:
        audio_in = ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=48000:cl=stereo"]
        amap = ["-map", "0:v", "-map", "1:a"]
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          *audio_in, *amap, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
                          "-t", f"{dur:.2f}", str(out)], stdin=subprocess.PIPE)
    cam_rnd = random.Random(seed + 1)
    for f in range(int(dur * FPS)):
        t = f / FPS
        gt = ctx["clock"] + t      # 動画全体の時間（背景のしまを途切れずに流す）
        off = int(gt * 140) % period
        frame = bg.crop((0, off, W, off + H))
        if scene.fx == "lines" or (scene.fx == "flash" and t < .6):
            ln = lines[f // 2 % 2]
            frame.paste(ln, (0, 0), ln)
        for i in order:
            c, im = scene.cast[i], imgs[i]
            dx, dy, sx, sy, rot = pose(c.get("move", "idle"), t,
                                       scene.talk and c["who"] == scene.speaker and t < talk_until, phases[i])
            if t < .16 and c.get("move") not in ("enter_left", "enter_right", "pop"):
                q = 1 - t / .16          # カットの頭で全員が軽くつぶれる（拍に乗る）
                sx, sy = sx * (1 + .10 * q), sy * (1 - .10 * q)
            w, h = max(2, int(im.width * sx)), max(2, int(im.height * sy))
            s = im if (w, h) == im.size else im.resize((w, h), Image.BILINEAR)
            if rot:
                s = s.rotate(rot, resample=Image.BILINEAR, expand=True)
            cx = int(W * xs[i] + dx)
            lift = max(0.0, -dy) / 320
            sw_ = int(im.width * .55 * (1 - .4 * min(1, lift)))
            ImageDraw.Draw(frame).ellipse([cx - sw_ // 2, GROUND + 22, cx + sw_ // 2, GROUND + 52],
                                          fill=(0, 0, 0) if scene.dark else tuple(int(v * .45) for v in ctx["floor"]))
            frame.paste(s, (int(cx - s.width / 2), int(GROUND + 40 - s.height + dy)), s)
        frame = camera(frame, scene.fx, t, cam_rnd, focus)   # 寄り・揺れは絵だけ（文字は動かさない）
        if scene.top is not None:
            k = max(.05, spring(t, .8, 3.4)) if t < .6 else 1.0
            rot = 3 * math.sin(gt * 3)
            st = scene.top
            if k != 1.0:
                st = st.resize((max(2, int(st.width * k)), max(2, int(st.height * k))), Image.BILINEAR)
            st = st.rotate(rot, resample=Image.BILINEAR, expand=True)
            frame.paste(st, (int(W / 2 - st.width / 2), int((230 if scene.overlay is not None else 330) - st.height / 2)), st)
        if scene.overlay is not None:
            ov = scene.overlay
            frame.paste(ov, (int(W / 2 - ov.width / 2), int(H * .31 - ov.height / 2 + (60 if scene.top is not None else 0))), ov)
        if scene.sub is not None:
            frame.paste(scene.sub, (0, H - 330), scene.sub)
        if scene.fx == "flash" and t < .15:
            frame = Image.blend(frame, Image.new("RGB", (W, H), "white"), .85 * (1 - t / .15))
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    p.wait()
    ctx["clock"] += dur


def outlined(im, px=12):
    """キャラのまわりに白いフチ（しま模様の背景から浮き立たせる・ステッカー風）"""
    from PIL import ImageFilter
    pad = px + 2
    big = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2))
    big.paste(im, (pad, pad), im)
    a = big.split()[3].point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.MaxFilter(px * 2 + 1))
    white = Image.new("RGBA", big.size, (255, 255, 255, 255))
    white.putalpha(a)
    white.alpha_composite(big)
    return white


def clean_cast(cast):
    out = []
    for c in cast or []:
        if c.get("who") in CHARAS and not any(o["who"] == c["who"] for o in out):
            out.append({"who": c["who"], "face": c.get("face") if c.get("face") in FACES else "normal",
                        "move": c.get("move") if c.get("move") in MOVES else "idle"})
    return out[:3] or [{"who": "penta", "face": "normal", "move": "idle"}]


def beat_duration(wav, text):
    if wav:
        return max(.9, duration(wav) + .08)
    return min(2.2, max(1.0, .9 + .055 * len(text or "")))


def make_video(cfg, script, out_dir, seed):
    work = cfg["work_dir"] / "aruaru" / out_dir.name
    work.mkdir(parents=True, exist_ok=True)
    chara_dir = cfg["work_dir"] / "aruaru" / "chara_v2"
    if not (chara_dir / "kami_smug.png").exists():
        build_all(chara_dir)
    sprites = {(c, f): outlined(Image.open(chara_dir / f"{c}_{f}.png").convert("RGBA")) for c in CHARAS for f in FACES}
    se_dir = meme.ensure_se(cfg["work_dir"])
    pal = PALETTES[seed % len(PALETTES)]
    bg, period = make_background(pal, seed)
    bg_dark, _ = make_background(((70, 20, 90), (15, 5, 30)), seed)   # カットの“こわい場面”用
    ctx = {"bg": bg, "bg_dark": bg_dark, "period": period, "lines": speed_lines(seed), "sprites": sprites,
           "clock": 0.0, "floor": tuple(int(c * .55) for c in pal[1])}
    sticker_color = STICKERS[seed % len(STICKERS)]
    SNAP["beat"] = None if bgm.has_library() else 60 / bgm.bpm_for(seed)
    beats = script.get("beats") or script.get("scenes") or []

    def se_file(name):
        f = se_dir / f"{name}.wav"
        return f if name and name != "none" and f.exists() else None

    parts, used = [], set()

    # ① フック：いちばんおかしいカットをチラ見せ
    hi = min(max(0, int(script.get("hook_index", len(beats) // 2))), len(beats) - 1)
    hb = beats[hi]
    hcast = clean_cast(hb.get("cast"))
    hook = Scene(hcast, None, top=None, sub=None, fx="lines",
                 overlay=text_sticker(script.get("hook_text") or "これ、＊わかる人＊いる？", size=96, color=(255, 255, 255)),
                 talk=False, dark=any(c["who"] == "kami" for c in hcast))
    mp4 = work / "hook.mp4"
    render(hook, ctx, .95, [se_file("don")], mp4, seed * 100 + 98)
    parts.append(mp4)

    # ② 本編
    for i, b in enumerate(beats):
        cast = clean_cast(b.get("cast"))
        speaker = b.get("speaker") if b.get("speaker") in CHARAS else cast[0]["who"]
        if not any(c["who"] == speaker for c in cast):
            cast = (cast + [{"who": speaker, "face": "normal", "move": "pop"}])[-3:]
        used.add(speaker)
        face = next((c["face"] for c in cast if c["who"] == speaker), "normal")
        wav = voice(b.get("voice") or b.get("text"), speaker, work / f"v{i}.wav", face)
        dur = beat_duration(wav, b.get("voice"))
        fx = b.get("fx") if b.get("fx") in FXS else "none"
        kami_in = speaker == "kami"
        sc = Scene(cast, speaker, top=text_sticker(b.get("text", ""), color=sticker_color),
                   sub=subtitle(b.get("voice", ""), speaker) if b.get("voice") else None, fx=fx,
                   closeup=(i % 2 == 1 and fx not in ("zoom",)), dark=kami_in)
        extra = []
        if kami_in:
            extra.append(se_file("horror"))
        if any(c["move"] == "jump" for c in cast):
            extra.append(se_file("boing"))
        mp4 = work / f"b{i:02d}.mp4"
        render(sc, ctx, dur, [wav, se_file(b.get("se"))] + extra, mp4, seed * 100 + i)
        parts.append(mp4)

    # ③ ひとこと対策
    tip = script.get("tip", "")
    tip_top = text_sticker("ひとこと対策", size=80, color=(120, 230, 160))
    tip_box = text_sticker(tip, size=78, color=(255, 255, 255))
    cast3 = [{"who": "keshi", "face": "happy", "move": "bounce"}, {"who": "penta", "face": "smug", "move": "wobble"},
             {"who": "kami", "face": "happy", "move": "bounce"}]
    wav = voice(tip, "penta", work / "vtip.wav", "happy")
    mp4 = work / "tip.mp4"
    render(Scene(cast3, "penta", top=tip_top, overlay=tip_box, fx="zoom"), ctx,
           max(1.8, (duration(wav) + .2) if wav else 2.4), [wav, se_file("kira")], mp4, seed * 100 + 97)
    parts.append(mp4)
    used.add("penta")

    # ④ コメント誘導
    cta = script.get("cta") or "あなたはどっち派？"
    wav = voice(cta, "keshi", work / "vcta.wav")
    mp4 = work / "cta.mp4"
    render(Scene([{"who": "penta", "face": "happy", "move": "bounce"}, {"who": "keshi", "face": "happy", "move": "bounce"}],
                 "keshi", top=text_sticker(cta, size=88, color=(255, 245, 120)),
                 overlay=outline_text("コメントで教えて！", 76, fill=(255, 255, 255)), fx="none"),
           ctx, max(1.6, (duration(wav) + .2) if wav else 2.0), [wav, se_file("pop")], mp4, seed * 100 + 96)
    parts.append(mp4)
    used.add("keshi")

    # つなげる → BGMを重ねる
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    joined = work / "joined.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", str(joined)], check=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / "あるある.mp4"
    bgm_path, bgm_credit = bgm.pick(cfg["work_dir"] / "aruaru", ctx["clock"], seed)
    bgm.mix_into(joined, bgm_path, final, volume=(cfg.get("aruaru", {}) or {}).get("bgm_volume", .32))

    tags = " ".join(script.get("hashtags", []) + ["#Shorts"])
    credits = sorted({VOICE["credits"][w] for w in used if VOICE["speakers"].get(w) is not None})
    credit_lines = []
    if credits:
        credit_lines.append("音声：" + "、".join(credits))
    if bgm_credit:
        credit_lines.append("BGM：" + bgm_credit)
    credit = ("\n\n" + "\n".join(credit_lines)) if credit_lines else ""
    desc = (f"{script['title']}\n\n💬 {cta} コメントで教えてね！\n📝 ひとこと対策：{tip}\n\n"
            f"えんぴつのペンタ、消しゴムのケシ、テスト用紙のカミがお届けする中高生の「あるある」。{credit}\n\n{tags}")
    (out_dir / "あるある_概要欄.txt").write_text(f"【タイトル】\n{script['title']}\n\n【概要欄】\n{desc}",
                                              encoding="utf-8")
    script = {**script, "_duration": round(ctx["clock"], 2), "_made": dt.datetime.now().isoformat()}
    (out_dir / "台本.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return final


def ask_script(cfg, history, seed):
    if not shutil.which("claude"):
        return None
    keys = list(FORMATS)
    key = keys[seed % len(keys)]
    names = {"aruaru": "あるある", "tokucho": "〇〇な人の特徴", "quiz": "1秒クイズ", "sensei": "先生あるある",
             "senshuken": "選手権"}
    today = dt.date.today()
    prompt = PROMPT.format(format_key=key, format_name=names[key], format_desc=FORMATS[key],
                           date=today.strftime("%-m月%-d日") if sys.platform != "win32" else today.isoformat(),
                           season=SEASON_HINT[today.month], history="、".join(history[-80:]) or "（なし）")
    r = subprocess.run(["claude", "-p", "--model", cfg.get("claude_model", "sonnet")],
                       input=prompt, capture_output=True, text=True, timeout=600)
    m = re.search(r"\{.*\}", r.stdout, re.S)
    return json.loads(m.group(0)) if m else None


def start_engine():
    """VOICEVOXに接続できなければ、kirinuki/voicevox_engine/run を起動する（終わったら自動で止める）"""
    import atexit
    import time
    import urllib.request

    def alive():
        try:
            with urllib.request.urlopen(f"{VOICE['url']}/version", timeout=3):
                return True
        except Exception:
            return False

    if alive():
        return
    run = HERE.parent / "voicevox_engine" / "run"
    if not run.exists():
        return
    try:
        run.chmod(0o755)
    except OSError:
        pass
    proc = subprocess.Popen([str(run), "--host", "127.0.0.1", "--port", "50021"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(run.parent))
    atexit.register(proc.terminate)
    for _ in range(90):   # 起動に少し時間がかかる
        if alive():
            print("VOICEVOXエンジンを起動しました")
            return
        if proc.poll() is not None:
            print("VOICEVOXエンジンが起動できませんでした（声なしで作ります）")
            return
        time.sleep(1)


def setup_voices(acfg):
    v = acfg.get("voicevox", {}) or {}
    if not v.get("enabled"):
        return
    start_engine()
    VOICE["speed"] = v.get("speed", 1.2)
    VOICE["intonation"] = v.get("intonation", 1.25)
    VOICE["face_ids"] = {}
    for who, m in (v.get("face_styles") or {}).items():
        name = (v.get("voices") or {}).get(who)
        VOICE["face_ids"][who] = {f: find_speaker(name, st) for f, st in m.items()}
    for who, name in (v.get("voices") or {}).items():
        if who in CHARAS and name:
            VOICE["speakers"][who] = find_speaker(name, (v.get("styles") or {}).get(who, "ノーマル"))
            VOICE["credits"][who] = f"VOICEVOX:{name}"
    if not any(s is not None for s in VOICE["speakers"].values()):
        print("VOICEVOXに接続できません（アプリが起動していない？）→ 声なしで作ります")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("-n", type=int)
    a = ap.parse_args()
    cfg = load_config()
    acfg = cfg.get("aruaru", {}) or {}
    if not a.demo and not acfg.get("enabled", True):
        print("aruaru.enabled が false なので作りません")
        return
    setup_voices(acfg)
    hist_path = cfg["work_dir"] / "aruaru_history.json"
    history = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else []
    n = 1 if a.demo else (a.n or acfg.get("per_day", 2))
    today = dt.date.today().strftime("%Y%m%d")
    for k in range(n):
        seed = len(history) + k
        script = DEMO if a.demo else ask_script(cfg, history, seed)
        if not script:
            print("台本を作れませんでした（claude コマンドを確認してください）")
            return
        out = cfg["output_dir"] / "あるある" / f"{today}-{k + 1}"
        final = make_video(cfg, script, out, seed=seed)
        if not a.demo:
            history.append(script.get("topic", script["title"]))
            hist_path.write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
        print(f"あるあるショート完成：{final}")


if __name__ == "__main__":
    main()
