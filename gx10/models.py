#!/usr/bin/env python3
"""Fetch pinned Nibbler model files. Only the download operation uses the network."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "installer/models.json"


sys.path.insert(0,str(ROOT/'gx10'))
from profiles import entries,profile,record,verified

def validate(p, m, full):
    if not p.is_file() or p.stat().st_size != m["size"]:
        raise ValueError(f"Missing or incorrect size: {p} (expected {m['size']} bytes)")
    if full:
        h = hashlib.sha256()
        with p.open("rb") as f:
            for block in iter(lambda: f.read(4 << 20), b""):
                h.update(block)
        if h.hexdigest() != m["sha256"]:
            raise ValueError(f"SHA256 mismatch: {p}. Move this file aside before retrying.")


def check_layout(root, files):
    for folder in {p.parent for p in files}:
        for weight in (root / folder).glob("*.safetensors"):
            if weight.relative_to(root) not in files:
                raise ValueError(f"Extra weight file: {weight}. Use separate folders for different checkpoints.")


def fetch(root, missing):
    if not missing:
        return
    base = os.getenv("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("HF_ENDPOINT must be HTTPS")
    by_disk = {}
    for p, m in missing:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".part")
        if tmp.is_symlink() or (tmp.exists() and not tmp.is_file()):
            raise ValueError(f"Invalid partial file: {tmp}")
        remaining = m["size"] - (tmp.stat().st_size if tmp.exists() else 0)
        if remaining < 0:
            raise ValueError(f"Oversized partial file: {tmp}")
        disk = p.parent.stat().st_dev
        by_disk[disk] = by_disk.get(disk, 0) + remaining
        if shutil.disk_usage(p.parent).free < by_disk[disk]:
            raise ValueError(f"Insufficient disk space at {p.parent}. Download needs at least {by_disk[disk]} bytes.")
    for p, m in missing:
        tmp = p.with_name(p.name + ".part")
        s = m["source"]
        url = f"{base}/{s['repo']}/resolve/{s['commit']}/{s['path']}"
        print(f"Getting {p} ({m['size']} bytes)", flush=True)
        if not tmp.exists() or tmp.stat().st_size < m["size"]:
            cmd = ["curl", "-q", "--proto", "=https", "--proto-redir", "=https", "-fL",
                   "--retry", "4", "--connect-timeout", "30", "--speed-limit", "1",
                   "--speed-time", "120", "-C", "-", "-o", str(tmp), url]
            if subprocess.run(cmd).returncode:
                raise ValueError(f"Download failed for {p.name}; retry to resume. If Range is unsupported, "
                                 f"move {tmp} aside before restarting.")
        validate(tmp, m, True)
        if p.exists() or p.is_symlink():
            raise ValueError(f"Destination appeared during download: {p}")
        tmp.rename(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path, nargs="?", default=Path(os.getenv("MODELS",ROOT / "models")))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--verify", action="store_true", help="offline SHA-256 check")
    g.add_argument("--check", action="store_true", help="offline filenames and sizes only")
    g.add_argument("--list", action="store_true")
    ap.add_argument("--tokenizer-only", action="store_true")
    args = ap.parse_args()
    files = entries(args.tokenizer_only)
    root = args.directory.expanduser().resolve()
    if args.list:
        for path, m in files.items():
            print(root / path, m["size"])
        return
    offline = args.verify or args.check
    with contextlib.ExitStack() as stack:
        if not offline:
            root.mkdir(parents=True, exist_ok=True)
            fd = stack.enter_context((root / ".gx10-download.lock").open("a"))
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("Another download is already using this model directory")
        if not args.tokenizer_only:
            check_layout(root, files)
        missing = []
        for rel, m in files.items():
            p = root / rel
            if not offline and not p.exists() and not p.is_symlink():
                missing.append((p, m))
            else:
                print("Checking", p, flush=True)
                validate(p, m, not args.check)
        fetch(root, missing)
        if not args.tokenizer_only:
            if not args.check:
                record(root,profile())
            elif profile()=='lelabs' and not verified(root,profile()):
                raise ValueError('Le-Labs 首次使用或文件变更后请先执行 SHA-256 校验')
        print("OK:", len(files), "files,", "size check only" if args.check else "SHA256 verified")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as e:
        sys.exit(str(e))
