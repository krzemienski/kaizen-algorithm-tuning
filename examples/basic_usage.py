#!/usr/bin/env python3
"""Basic usage of kaizen-algorithm-tuning.

Demonstrates the PDCA (Plan-Do-Check-Act) cycle for iterative
precision improvement with automatic checkpoint/revert:
1. Define an evaluator and change applier
2. Run individual PDCA cycles
3. Execute a full Kaizen campaign
4. Save and review campaign reports
"""

from pathlib import Path
from kaizen_algorithm_tuning.core import (
    AccuracyMetrics,
    CycleResult,
    PDCACycle,
    run_kaizen_campaign,
    save_campaign_report,
)


# --- Custom evaluator: scores based on a simple threshold ---
def my_evaluator(config: dict) -> AccuracyMetrics:
    """Evaluate configuration against a synthetic benchmark."""
    threshold = config.get("threshold", 0.5)
    # Simulate: lower threshold catches more but adds false positives
    precision = max(0.0, min(1.0, 0.95 - (0.5 - threshold) * 0.3))
    recall = max(0.0, min(1.0, 0.70 + (0.5 - threshold) * 0.5))
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    return AccuracyMetrics(precision=precision, recall=recall, f1=f1)


# --- Custom change applier: adjusts threshold by hypothesis ---
def my_change_applier(config: dict, hypothesis: str) -> dict:
    """Apply a single change to the configuration based on hypothesis."""
    new_config = dict(config)
    if "lower threshold" in hypothesis.lower():
        new_config["threshold"] = config.get("threshold", 0.5) - 0.05
    elif "raise threshold" in hypothesis.lower():
        new_config["threshold"] = config.get("threshold", 0.5) + 0.05
    elif "add smoothing" in hypothesis.lower():
        new_config["smoothing"] = True
    return new_config


def main() -> None:
    initial_config = {"threshold": 0.5, "smoothing": False}

    # --- 1. Run a single PDCA cycle ---
    print("=== Single PDCA Cycle ===\n")
    cycle = PDCACycle(
        evaluator=my_evaluator,
        change_applier=my_change_applier,
    )

    baseline = my_evaluator(initial_config)
    print(f"Baseline: P={baseline.precision:.3f} R={baseline.recall:.3f} F1={baseline.f1:.3f}")

    result = cycle.run(
        config=initial_config,
        hypothesis="Lower threshold to improve recall",
    )
    print(f"\nCycle result:")
    print(f"  Hypothesis: {result.hypothesis}")
    print(f"  Improved: {result.improved}")
    print(f"  Before F1: {result.before.f1:.3f}")
    print(f"  After F1:  {result.after.f1:.3f}")
    print(f"  Delta:     {result.delta:+.3f}")
    print(f"  Config:    {result.config}")

    # --- 2. Run a full Kaizen campaign ---
    print("\n=== Kaizen Campaign (5 cycles) ===\n")
    hypotheses = [
        "Lower threshold to improve recall",
        "Lower threshold further for more recall",
        "Raise threshold to recover precision",
        "Add smoothing to reduce noise",
        "Lower threshold slightly for balance",
    ]

    results = run_kaizen_campaign(
        initial_config=initial_config,
        hypotheses=hypotheses,
        evaluator=my_evaluator,
        change_applier=my_change_applier,
    )

    for i, r in enumerate(results, 1):
        status = "IMPROVED" if r.improved else "REVERTED"
        print(f"  Cycle {i}: [{status}] {r.hypothesis[:40]:<40} F1={r.after.f1:.3f} (delta={r.delta:+.3f})")

    final = results[-1]
    print(f"\nFinal config: {final.config}")
    print(f"Final F1:     {final.after.f1:.3f}")

    # --- 3. Save campaign report ---
    report_path = Path("kaizen_report.json")
    save_campaign_report(results, report_path)
    print(f"\nReport saved to {report_path}")


if __name__ == "__main__":
    main()
