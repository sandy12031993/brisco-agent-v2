#!/usr/bin/env python3
"""Analysis Agent CLI - Main entrypoint for all analysis modes."""

import argparse
import sys
from pathlib import Path

# Add analysis module to path
sys.path.insert(0, str(Path(__file__).parent))

from analysis.config import Config
from analysis.modes.init import InitMode
from analysis.modes.slice import SliceMode
from analysis.modes.merge import MergeMode
from analysis.modes.hints import HintsMode
from analysis.modes.qa import QAMode


def main():
    """Main CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="Analysis Agent - Extract facts from legacy codebases",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="mode", help="Analysis mode")

    # INIT mode
    init_parser = subparsers.add_parser("init", help="Initialize job and detect tools")
    init_parser.add_argument("--job", required=True, help="Job ID")
    init_parser.add_argument("--config", default="/agent/analysis/agent.config.json", help="Config file path")

    # SLICE mode
    slice_parser = subparsers.add_parser("slice", help="Build dependency graph and extract facts")
    slice_parser.add_argument("--job", required=True, help="Job ID")
    slice_parser.add_argument("--seed", required=True, help="Seed file or folder path")
    slice_parser.add_argument("--task", default="main", help="Task ID (default: main)")
    slice_parser.add_argument("--max-depth", type=int, default=5, help="Max dependency depth")

    # MERGE mode
    merge_parser = subparsers.add_parser("merge", help="Normalize scratch files to inventory.json")
    merge_parser.add_argument("--job", required=True, help="Job ID")

    # HINTS mode
    hints_parser = subparsers.add_parser("hints", help="Generate mapping hints and planner refs")
    hints_parser.add_argument("--job", required=True, help="Job ID")
    hints_parser.add_argument("--task", required=True, help="Task ID")
    hints_parser.add_argument("--feature", help="Feature name (e.g., /shopify/stores)")

    # QA mode
    qa_parser = subparsers.add_parser("qa", help="Validate outputs against schemas")
    qa_parser.add_argument("--job", required=True, help="Job ID")

    args = parser.parse_args()

    if not args.mode:
        parser.print_help()
        sys.exit(1)

    try:
        # Load config
        config = Config(args.config if hasattr(args, 'config') else "/agent/analysis/agent.config.json")

        # Execute mode
        if args.mode == "init":
            mode = InitMode(config)
            success = mode.run(args.job)
        elif args.mode == "slice":
            mode = SliceMode(config)
            success = mode.run(args.job, args.seed, args.task, args.max_depth)
        elif args.mode == "merge":
            mode = MergeMode(config)
            success = mode.run(args.job)
        elif args.mode == "hints":
            mode = HintsMode(config)
            success = mode.run(args.job, args.task, args.feature)
        elif args.mode == "qa":
            mode = QAMode(config)
            success = mode.run(args.job)
        else:
            print(f"Unknown mode: {args.mode}")
            sys.exit(1)

        sys.exit(0 if success else 1)

    except Exception as e:
        print(f"[FATAL] {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
