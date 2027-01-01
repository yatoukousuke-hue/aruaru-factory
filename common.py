"""共通処理：設定・状態ファイル・パス"""
import json
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["output_dir"] = Path(os.path.expanduser(cfg["output_dir"]))
    cfg["work_dir"] = Path(os.path.expanduser(cfg["work_dir"]))
    cfg["output_dir"].mkdir(parents=True, exist_ok=True)
    cfg["work_dir"].mkdir(parents=True, exist_ok=True)
    return cfg


def state_path(cfg):
    return cfg["work_dir"] / "state.json"


def load_state(cfg):
    p = state_path(cfg)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"videos": {}, "candidates": {}}


def save_state(cfg, state):
    state_path(cfg).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def source_by_name(cfg, name):
    for s in cfg["sources"]:
        if s["name"] == name:
            return s
    raise KeyError(name)


def fmt_ts(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"
