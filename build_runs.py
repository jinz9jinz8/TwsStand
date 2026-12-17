"""ビルド単位の出力先を確保し、成功したビルドをブランチごとに検索する。"""
from datetime import datetime, timezone, timedelta
from itertools import count
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
JST = timezone(timedelta(hours=9))


def git(*args):
    try:
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return ""


def branch_name():
    branch = git("branch", "--show-current")
    if branch:
        return branch
    commit = git("rev-parse", "--short", "HEAD")
    return f"detached-{commit}" if commit else "no-git"


def reserve(branch):
    stamp = datetime.now(JST).strftime("%Y%m%d-%H%M%S")
    # WindowsとUnixでファイル名に使えない文字だけを置換する。
    slug = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", branch)
    OUTPUT.mkdir(exist_ok=True)
    for serial in count(1):
        folder = OUTPUT / f"{stamp}-{slug}-{serial:03d}"
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        for name in ("print", "assembly", "render", "images", "analysis"):
            (folder / name).mkdir()
        return folder


def start():
    branch = branch_name()
    folder = reserve(branch)
    os.environ["TWS_BUILD_DIR"] = str(folder)
    commit = git("rev-parse", "--verify", "HEAD") or None
    tags = git("tag", "--points-at", commit).splitlines() if commit else []
    dirty = bool(git("status", "--porcelain")) if commit else None
    label = ", ".join(tags) or (commit[:12] if commit else branch)
    if dirty:
        label += "（未コミット変更あり）"
    print(f"TWS充電スタンド {label}  {folder.relative_to(ROOT)}/", flush=True)
    return folder, {"branch": branch, "tags": tags, "commit": commit, "dirty": dirty}


def start_part():
    """部品だけの単独生成でも、既存のビルドを上書きしない。"""
    if not os.getenv("TWS_BUILD_DIR"):
        start()


def finish(folder, info):
    # 最後にアトミックに公開し、途中で失敗した出力を自動選択から除外する。
    tmp = folder / "build.json.tmp"
    tmp.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(folder / "build.json")


def current():
    if folder := os.getenv("TWS_BUILD_DIR"):
        return Path(folder)
    branch = branch_name()
    candidates = []
    for path in OUTPUT.glob("*/build.json"):
        if not re.fullmatch(r"\d{8}-\d{6}-.+-\d{3,}", path.parent.name):
            continue
        try:
            info = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(info, dict) and info.get("branch") == branch:
            stamp, serial = path.parent.name.rsplit("-", 1)
            candidates.append((stamp, int(serial), path.parent))
    if not candidates:
        raise FileNotFoundError(f"{branch} のビルドがありません。先に python build.py を実行してください。")
    return max(candidates)[2]
