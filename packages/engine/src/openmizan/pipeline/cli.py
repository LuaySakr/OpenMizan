"""OpenMizan CLI (fetch-sec, evaluate, build-demo)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from openmizan.adapters.http_client import SafeHttpClient
from openmizan.adapters.sec_edgar import SecEdgarAdapter, normalize_cik
from openmizan.pipeline.orchestrator import (
    evaluate_sec_snapshot,
    load_sec_fixture_pair,
    parse_utc_datetime,
)
from openmizan.rules.evaluator import canonical_report_json


def _cmd_fetch_sec(args: argparse.Namespace) -> int:
    cik10 = normalize_cik(args.cik)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    client = SafeHttpClient(user_agent=args.user_agent, cache_dir=out_dir / ".cache")
    adapter = SecEdgarAdapter(client)
    sub, sub_snap = adapter.fetch_submissions(cik10)
    cf, cf_snap = adapter.fetch_companyfacts(cik10)
    (out_dir / f"CIK{cik10}_submissions.json").write_text(
        json.dumps(sub, indent=2, sort_keys=True), encoding="utf-8"
    )
    (out_dir / f"CIK{cik10}_companyfacts.json").write_text(
        json.dumps(cf, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(f"Fetched CIK{cik10}: sub_sha={sub_snap.sha256[:12]} cf_sha={cf_snap.sha256[:12]}")
    return 0


def _cmd_evaluate(args: argparse.Namespace) -> int:
    cik10 = normalize_cik(args.cik)
    fixtures_dir = Path(args.fixtures_dir)
    sub, cf, combined_sha = load_sec_fixture_pair(fixtures_dir, cik10)
    eff = parse_utc_datetime(args.effective_time)
    price = Decimal(args.manual_price) if args.manual_price else None
    pdate = date.fromisoformat(args.manual_price_date) if args.manual_price_date else None
    report, _ = evaluate_sec_snapshot(
        sub,
        cf,
        combined_sha,
        eff,
        manual_price=price,
        manual_price_date=pdate,
    )
    if args.out:
        Path(args.out).write_text(canonical_report_json(report), encoding="utf-8")
    else:
        print(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False))
    return 0


def _cmd_build_demo(args: argparse.Namespace) -> int:
    fixtures_dir = Path(args.fixtures_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    eff = parse_utc_datetime(args.effective_time)
    written: list[str] = []
    for sub_path in sorted(fixtures_dir.glob("CIK*_submissions.json")):
        cik10 = sub_path.name.split("_")[0].replace("CIK", "")
        sub, cf, sha = load_sec_fixture_pair(fixtures_dir, cik10)
        report, _ = evaluate_sec_snapshot(sub, cf, sha, eff)
        target = out_dir / f"{report.identity.instrument_id.replace(':', '_')}.json"
        target.write_text(canonical_report_json(report), encoding="utf-8")
        written.append(target.name)
    print(f"Built {len(written)} demo report(s): {', '.join(written)}")
    return 0


def _cmd_serve_local(args: argparse.Namespace) -> int:
    from openmizan.api.handler import serve_local

    print(f"Serving OpenMizan local HTTP API at http://{args.host}:{args.port}")
    serve_local(host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="openmizan", description="OpenMizan deterministic CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch-sec", help="Fetch public-domain SEC EDGAR JSON snapshots")
    p_fetch.add_argument("cik")
    p_fetch.add_argument("--user-agent", required=True)
    p_fetch.add_argument("--out-dir", default="data/snapshots")
    p_fetch.set_defaults(func=_cmd_fetch_sec)

    p_eval = sub.add_parser("evaluate", help="Evaluate cached SEC EDGAR fixture pair")
    p_eval.add_argument("cik")
    p_eval.add_argument("--fixtures-dir", default="data/fixtures/sec")
    p_eval.add_argument("--effective-time", default="2026-12-19T00:00:00+00:00")
    p_eval.add_argument("--manual-price", default=None)
    p_eval.add_argument("--manual-price-date", default=None)
    p_eval.add_argument("--out", default=None)
    p_eval.set_defaults(func=_cmd_evaluate)

    p_demo = sub.add_parser("build-demo", help="Build static demo reports from cached SEC fixtures")
    p_demo.add_argument("--fixtures-dir", default="data/fixtures/sec")
    p_demo.add_argument("--out-dir", default="data/published/reports")
    p_demo.add_argument("--effective-time", default="2026-12-19T00:00:00+00:00")
    p_demo.set_defaults(func=_cmd_build_demo)

    p_srv = sub.add_parser("serve-local", help="Serve local HTTP API v2 mirror without AWS")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8000)
    p_srv.set_defaults(func=_cmd_serve_local)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
