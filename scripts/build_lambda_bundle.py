#!/usr/bin/env python3
"""Deterministically bundle OpenMizan Python 3.12 engine and static data for AWS Lambda."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE_SRC = ROOT / "packages" / "engine" / "src" / "openmizan"
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "infra" / "cdk" / "lambda_dist"

API_ENTRYPOINT = '''"""AWS Lambda HTTP API v2 entrypoint for OpenMizan."""

from __future__ import annotations

from typing import Any

from openmizan.api.handler import handle_api_event


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    return handle_api_event(event, context)
'''

WORKER_ENTRYPOINT = '''"""AWS Lambda SQS ingestion worker entrypoint for OpenMizan."""

from __future__ import annotations

from typing import Any

from openmizan.api.worker import handle_sqs_batch


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    return handle_sqs_batch(event)
'''


def build_bundle(*, out_dir: Path = OUT_DIR, with_deps: bool = False) -> Path:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(
        ENGINE_SRC,
        out_dir / "openmizan",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    data_out = out_dir / "data"
    for sub in ("rules", "mappings", "corrections", "published"):
        src = DATA_DIR / sub
        if src.exists():
            shutil.copytree(src, data_out / sub)

    (out_dir / "api_entrypoint.py").write_text(API_ENTRYPOINT, encoding="utf-8")
    (out_dir / "worker_entrypoint.py").write_text(WORKER_ENTRYPOINT, encoding="utf-8")

    if with_deps:
        cmd = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--target",
            str(out_dir),
            "--platform",
            "manylinux2014_x86_64",
            "--implementation",
            "cp",
            "--python-version",
            "3.12",
            "--only-binary=:all:",
            "--upgrade",
            "pydantic>=2.9,<3.0",
            "defusedxml>=0.7.1,<1.0",
            "httpx>=0.27,<1.0",
        ]
        subprocess.run(cmd, check=True)

    print(
        f"build_lambda_bundle: wrote asset bundle to {out_dir} (with_deps={with_deps})"
    )
    return out_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build OpenMizan AWS Lambda asset bundle"
    )
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument(
        "--with-deps",
        action="store_true",
        help="Install Linux Python 3.12 runtime wheels (for real AWS deployment)",
    )
    args = parser.parse_args(argv)
    build_bundle(out_dir=args.out_dir, with_deps=bool(args.with_deps))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
