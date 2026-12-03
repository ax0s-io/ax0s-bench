from __future__ import annotations

import argparse
from pathlib import Path

from .config import load_config
from .dataset import fetch_dataset
from .abstention import regrade_file
from .runner import run, verify_hashed_json, write_hashed_json


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="ax0s-bench")
    subparsers = result.add_subparsers(dest="command", required=True)
    fetch = subparsers.add_parser("fetch", help="fetch and verify the configured dataset")
    fetch.add_argument("--config", type=Path, required=True)
    execute = subparsers.add_parser("run", help="execute a benchmark condition")
    execute.add_argument("--config", type=Path, required=True)
    verify = subparsers.add_parser("verify", help="verify a result/calibration content hash")
    verify.add_argument("--receipt", type=Path, required=True)
    regrade = subparsers.add_parser("regrade-cat5", help="regrade saved category 5 predictions with the abstention rubric")
    regrade.add_argument("--receipt", type=Path, required=True)
    regrade.add_argument("--out", type=Path, required=True)
    return result


def main() -> None:
    cli = parser()
    args = cli.parse_args()
    if args.command == "verify":
        digest = verify_hashed_json(args.receipt)
        print(f"verified sha256: {digest}  {args.receipt}")
        return
    if args.command == "regrade-cat5":
        if args.out.resolve() == args.receipt.resolve() or (
            args.out.exists() and args.receipt.exists() and args.out.samefile(args.receipt)
        ):
            cli.error("--out must not refer to the same file as --receipt")
        verify_hashed_json(args.receipt)
        result = regrade_file(args.receipt)
        digest = write_hashed_json(args.out, result)
        cat5 = result["category_5"]
        historical = f" (v1 judge {cat5['v1_judge_correct']})" if "v1_judge_correct" in cat5 else ""
        print(f"{cat5['abstained']}/{cat5['questions']} abstained{historical}  sha256 {digest}  {args.out}")
        return
    config_path = args.config.resolve()
    config = load_config(config_path)
    repo = config_path.parent.parent
    if args.command == "fetch":
        fetch_dataset(config.dataset["source_url"], repo / config.dataset["path"], config.dataset["sha256"])
    else:
        receipt, calibration = run(config, repo)
        print(f"receipt: {receipt}")
        print(f"calibration: {calibration}")


if __name__ == "__main__":
    main()
