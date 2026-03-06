"""CLI entry point for Kaizen Algorithm Tuning."""

import argparse
import json
import sys
from pathlib import Path

from .core import (
    AccuracyMetrics, PDCACycle, DefaultFailureAnalyzer,
    DefaultHypothesisGenerator, run_kaizen_campaign,
    save_campaign_report, load_campaign_report,
)


def main():
    parser = argparse.ArgumentParser(
        prog="kaizen",
        description="PDCA cycle runner for systematic algorithm improvement",
    )
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="Run a Kaizen improvement campaign (demo mode)")
    run.add_argument("--cycles", type=int, default=12, help="Max cycles")
    run.add_argument("--target", type=float, default=0.95, help="Target accuracy")
    run.add_argument("--output", default="campaign_report.json", help="Report output path")

    view = sub.add_parser("view", help="View a campaign report")
    view.add_argument("report", help="Path to campaign report JSON")

    analyze = sub.add_parser("analyze", help="Analyze failure patterns from metrics")
    analyze.add_argument("--overall", type=float, required=True, help="Overall accuracy")
    analyze.add_argument("--types", required=True, help="JSON dict of type accuracies")

    args = parser.parse_args()

    if args.command == "run":
        _run_demo(args)
    elif args.command == "view":
        results = load_campaign_report(Path(args.report))
        for r in results:
            status = "COMMITTED" if r.committed else "REVERTED"
            print(f"Cycle {r.cycle_number}: {r.accuracy_delta:+.1%} [{status}] — {r.hypothesis[:80]}")
    elif args.command == "analyze":
        by_type = json.loads(args.types)
        metrics = AccuracyMetrics(overall=args.overall, by_type=by_type)
        analyzer = DefaultFailureAnalyzer()
        analysis = analyzer.analyze(metrics, {})
        print(f"Worst category: {analysis.worst_category} ({analysis.worst_accuracy:.1%})")
        print(f"Focus: {analysis.suggested_focus}")
        for p in analysis.failure_patterns:
            print(f"  - {p}")
    else:
        parser.print_help()


def _run_demo(args):
    """Run a demo campaign with a simulated evaluator."""
    import random
    random.seed(42)
    base = {"hard_cut": 0.96, "dissolve": 0.62, "wipe": 0.71}
    current = dict(base)

    class DemoEvaluator:
        def evaluate(self, params):
            return AccuracyMetrics(
                overall=sum(params.values()) / len(params),
                by_type=dict(params),
            )

    class DemoApplier:
        def apply(self, hypothesis, params):
            new_params = dict(params)
            worst = min(new_params, key=new_params.get)
            improvement = random.uniform(0.01, 0.04)
            new_params[worst] = min(new_params[worst] + improvement, 0.99)
            return new_params, f"Improved {worst} by {improvement:.2%}"

    results, final = run_kaizen_campaign(
        evaluator=DemoEvaluator(),
        initial_params=current,
        max_cycles=args.cycles,
        target_accuracy=args.target,
        change_applier=DemoApplier(),
    )
    save_campaign_report(results, Path(args.output))
    print(f"\nReport saved to {args.output}")


if __name__ == "__main__":
    main()
