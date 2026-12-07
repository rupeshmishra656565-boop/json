"""Step H — zip the 3 JSON files and clean up afterwards.

Files live only under TMP_DIR and are deleted after download or after
DOWNLOAD_TTL_SECONDS (10 min by default). Never log key contents.
"""
import json
import os
import zipfile
from pathlib import Path


def save_json(data: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def make_zip(json_paths: list[Path], zip_path: Path) -> Path:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in json_paths:
            zf.write(p, arcname=p.name)
    return zip_path


def delete_paths(paths) -> None:
    for p in paths:
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
