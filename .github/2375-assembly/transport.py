"""Build deterministic release transport parts from verified originals."""
import argparse
import ast
import csv
import hashlib
import io
import os
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools.release import guard_2375 as guard
from tools.release import publish

ROOT = Path(os.environ.get("DTOS_EVIDENCE_INPUT", "/dev/shm/2375"))
CURRENT = Path(os.environ.get("DTOS_ASSEMBLY", "/tmp/p8f/validation-2375"))
OUT = CURRENT / "tooling/.github/release-plans"
OUT.mkdir(parents=True, exist_ok=True)
RAW = CURRENT / "raw"
DRAFT = 504904774


def record(name, source, dest):
    with ZipFile(source) as archive:
        for member in archive.namelist():
            if not member.startswith(name + "/") or member.endswith("/"):
                continue
            target = guard.supplement_destination(dest, member[len(name) + 1:])
            yield target, archive.read(member)


def parts(path, family):
    rows = []
    with path.open("rb") as stream:
        for i in range(1, 5):
            data = stream.read(64 * 1024**2)
            if not data:
                break
            part = OUT / f"2375-{family}-{i:03d}.part"
            part.write_bytes(data)
            rows.append(dict(path=f".github/release-plans/{part.name}", bytes=len(data), sha256=guard.sha(data)))
        assert stream.read(1) == b""
    assert sum(row["bytes"] for row in rows) == path.stat().st_size
    return rows


def payload_digest(data):
    return {"bytes": len(data), "sha256": guard.sha(data)}


def writer(path, items, manifest_path, manifest):
    seen = {}
    with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=5) as archive:
        for name, raw in items:
            assert name not in seen, name
            if name.endswith(".png"):
                assert raw.startswith(b"\x89PNG\r\n\x1a\n"), name
            elif name == "account-label/review.jpg":
                assert raw.startswith(bytes.fromhex("ffd8ff")) and raw.endswith(bytes.fromhex("ffd9"))
                assert guard.sha(raw) == "b1a8b2685e01e7e0ca526ba9ea02c5c1637e67e9854151e08b61adce5e942767"
                assert not publish.TOKEN.search(raw), name
            elif name.endswith(".pdf"):
                assert raw.startswith(b"%PDF-"), name
            elif name == "local-resident-refresh/inputs/projections.sqlite3":
                assert raw.startswith(b"SQLite format 3\x00")
                assert guard.sha(raw) == "43541f6a3c738d0ebeac0794cdfd7c009bd27f450816919315b824b512a7b708"
            elif name.endswith(".zip"):
                assert raw.startswith(b"PK\x03\x04"), name
                with ZipFile(io.BytesIO(raw)) as z:
                    assert z.testzip() is None, name
            else:
                assert not publish.TOKEN.search(raw), name
                raw.decode()
            seen[name] = payload_digest(raw)
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, raw)
        archive.writestr(manifest_path, json.dumps(manifest | {
            "files": [dict(name=name, **row) for name, row in seen.items()]
        }, indent=2) + "\n")
    publish.verify_zip(path)
    with ZipFile(path) as archive:
        assert set(archive.namelist()) == set(seen) | {manifest_path}
        assert all(payload_digest(archive.read(name)) == value for name, value in seen.items())
    return dict(bytes=path.stat().st_size, sha256=publish.digest(path), entries=len(seen))
