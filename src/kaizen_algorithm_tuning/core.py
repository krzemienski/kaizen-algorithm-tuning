"""
Kaizen Algorithm Tuning — PDCA cycle runner for iterative precision improvement.

Implements the Plan-Do-Check-Act continuous improvement framework applied to
algorithm development. Each cycle enforces single-change discipline, automatic
revert on regression, and hypothesis-driven experimentation.
"""

from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional, Protocol


@dataclass(frozen=True)
class AccuracyMetrics:
    """Per-category accuracy breakdown."""
    overall: float
    by_type: dict[str, float]

    def to_dict(self) -> dict:
        return {"overall": self.overall, "by_type": dict(self.by_type)}

    @staticmethod
    def from_dict(d: dict) -> AccuracyMetrics:
        return AccuracyMetrics(overall=d["overall"], by_type=d["by_type"])


@dataclass(frozen=True)
class FailureAnalysis:
    """Analysis of where and why accuracy drops."""
    worst_category: str
    worst_accuracy: float
    failure_patterns: list[str]
    suggested_focus: str


@dataclass(frozen=True)
class CycleResult:
    """Immutable record of a single PDCA cycle."""
    cycle_number: int
    hypothesis: str
    change_description: str
    metrics_before: AccuracyMetrics
    metrics_after: AccuracyMetrics
    accuracy_delta: float
    committed: bool
    timestamp: str = ""
    duration_seconds: float = 0.0

    def to_dict(self) -> dict:
        return {
            "cycle_number": self.cycle_number,
            "hypothesis": self.hypothesis,
            "change_description": self.change_description,
            "metrics_before": self.metrics_before.to_dict(),
            "metrics_after": self.metrics_after.to_dict(),
            "accuracy_delta": round(self.accuracy_delta, 6),
            "committed": self.committed,
            "timestamp": self.timestamp,
            "duration_seconds": round(self.duration_seconds, 2),
        }


class Evaluator(Protocol):
    """Protocol for evaluating algorithm accuracy against ground truth."""
    def evaluate(self, params: dict[str, Any]) -> AccuracyMetrics: ...


class FailureAnalyzer(Protocol):
    """Protocol for analyzing failure patterns in current metrics."""
    def analyze(self, metrics: AccuracyMetrics, params: dict[str, Any]) -> FailureAnalysis: ...


class ChangeApplier(Protocol):
    """Protocol for applying a hypothesis-driven change to parameters."""
    def apply(self, hypothesis: str, params: dict[str, Any]) -> tuple[dict[str, Any], str]: ...


class HypothesisGenerator(Protocol):
    """Protocol for generating a hypothesis from failure analysis."""
    def generate(self, analysis: FailureAnalysis, history: list[CycleResult]) -> str: ...


class DefaultFailureAnalyzer:
    """Analyzes accuracy metrics to identify the weakest category."""

    def analyze(self, metrics: AccuracyMetrics, params: dict[str, Any]) -> FailureAnalysis:
        worst_cat = min(metrics.by_type, key=metrics.by_type.get)  # type: ignore[arg-type]
        worst_acc = metrics.by_type[worst_cat]
        gap = metrics.overall - worst_acc
        patterns = []
        if worst_acc < 0.7:
            patterns.append(f"{worst_cat} is critically underperforming at {worst_acc:.1%}")
        if gap > 0.15:
            patterns.append(f"{worst_cat} drags overall by {gap:.1%}")
        return FailureAnalysis(
            worst_category=worst_cat,
            worst_accuracy=worst_acc,
            failure_patterns=patterns,
            suggested_focus=f"Improve {worst_cat} detection (currently {worst_acc:.1%})",
        )


class DefaultHypothesisGenerator:
    """Generates hypotheses based on failure analysis and cycle history."""

    def generate(self, analysis: FailureAnalysis, history: list[CycleResult]) -> str:
        reverted = [h for h in history if not h.committed]
        focus = analysis.worst_category
        if reverted and reverted[-1].hypothesis.startswith(f"Improve {focus}"):
            return (
                f"Previous {focus} improvement reverted. "
                f"Try alternative approach: adjust threshold sensitivity for {focus} "
                f"instead of modifying detection window."
            )
        return (
            f"Improve {focus} detection from {analysis.worst_accuracy:.1%}. "
            f"Focus: {analysis.suggested_focus}."
        )


class PDCACycle:
    """Enforces Plan-Do-Check-Act discipline for algorithm improvement.

    Rules enforced by the act() method:
    1. Overall accuracy must improve (delta > 0)
    2. No individual type may regress by more than `regression_tolerance`
    3. If either condition fails, revert to checkpoint immediately
    """

    def __init__(
        self,
        evaluator: Evaluator,
        failure_analyzer: Optional[FailureAnalyzer] = None,
        hypothesis_generator: Optional[HypothesisGenerator] = None,
        change_applier: Optional[ChangeApplier] = None,
        regression_tolerance: float = 0.01,
    ):
        self.evaluator = evaluator
        self.failure_analyzer = failure_analyzer or DefaultFailureAnalyzer()
        self.hypothesis_generator = hypothesis_generator or DefaultHypothesisGenerator()
        self.change_applier = change_applier
        self.regression_tolerance = regression_tolerance
        self.history: list[CycleResult] = []
        self._checkpoint: dict[str, Any] = {}

    def plan(self, current_metrics: AccuracyMetrics, params: dict[str, Any]) -> str:
        """Analyze WHERE accuracy drops. Return a specific hypothesis."""
        analysis = self.failure_analyzer.analyze(current_metrics, params)
        hypothesis = self.hypothesis_generator.generate(analysis, self.history)
        return hypothesis

    def do(self, hypothesis: str, params: dict[str, Any]) -> tuple[dict[str, Any], str]:
        """Implement exactly one change. Return new params and description."""
        self._checkpoint = copy.deepcopy(params)
        if self.change_applier:
            new_params, description = self.change_applier.apply(hypothesis, params)
            return new_params, description
        return copy.deepcopy(params), "No change applier configured — params unchanged"

    def check(self, params: dict[str, Any]) -> AccuracyMetrics:
        """Evaluate against full ground truth corpus."""
        return self.evaluator.evaluate(params)

    def act(
        self,
        metrics_before: AccuracyMetrics,
        metrics_after: AccuracyMetrics,
        hypothesis: str,
        change: str,
        duration: float = 0.0,
    ) -> CycleResult:
        """Keep if improved overall without regressing any type beyond tolerance."""
        delta = metrics_after.overall - metrics_before.overall
        type_regressions = [
            t for t in metrics_before.by_type
            if t in metrics_after.by_type
            and metrics_after.by_type[t] < metrics_before.by_type[t] - self.regression_tolerance
        ]

        committed = delta > 0 and not type_regressions
        reverted_params = None if committed else self._checkpoint

        result = CycleResult(
            cycle_number=len(self.history) + 1,
            hypothesis=hypothesis,
            change_description=change,
            metrics_before=metrics_before,
            metrics_after=metrics_after,
            accuracy_delta=delta,
            committed=committed,
            timestamp=datetime.now(timezone.utc).isoformat(),
            duration_seconds=duration,
        )
        self.history.append(result)
        return result, reverted_params  # type: ignore[return-value]

    def get_checkpoint(self) -> dict[str, Any]:
        """Return the last saved checkpoint (for revert)."""
        return copy.deepcopy(self._checkpoint)


def run_kaizen_campaign(
    evaluator: Evaluator,
    initial_params: dict[str, Any],
    max_cycles: int = 20,
    target_accuracy: float = 0.95,
    failure_analyzer: Optional[FailureAnalyzer] = None,
    hypothesis_generator: Optional[HypothesisGenerator] = None,
    change_applier: Optional[ChangeApplier] = None,
    regression_tolerance: float = 0.01,
) -> tuple[list[CycleResult], dict[str, Any]]:
    """Run a full Kaizen improvement campaign.

    Returns the list of cycle results and the final parameter set.
    """
    cycle = PDCACycle(
        evaluator=evaluator,
        failure_analyzer=failure_analyzer,
        hypothesis_generator=hypothesis_generator,
        change_applier=change_applier,
        regression_tolerance=regression_tolerance,
    )
    params = copy.deepcopy(initial_params)
    current_metrics = evaluator.evaluate(params)
    print(f"Starting accuracy: {current_metrics.overall:.1%}")
    print(f"  By type: {', '.join(f'{k}={v:.1%}' for k, v in current_metrics.by_type.items())}")
    print()

    for i in range(max_cycles):
        if current_metrics.overall >= target_accuracy:
            print(f"Target accuracy {target_accuracy:.1%} reached after {i} cycles.")
            break

        start = time.monotonic()
        hypothesis = cycle.plan(current_metrics, params)
        print(f"Cycle {i + 1} hypothesis: {hypothesis}")

        new_params, change = cycle.do(hypothesis, params)
        metrics_after = cycle.check(new_params)
        elapsed = time.monotonic() - start

        result, reverted = cycle.act(current_metrics, metrics_after, hypothesis, change, elapsed)
        status = "COMMITTED" if result.committed else "REVERTED"
        print(f"  Result: {result.accuracy_delta:+.1%} [{status}]")
        print(f"  After: {metrics_after.overall:.1%} — {', '.join(f'{k}={v:.1%}' for k, v in metrics_after.by_type.items())}")
        print()

        if result.committed:
            params = new_params
            current_metrics = metrics_after
        elif reverted is not None:
            params = reverted

    final_metrics = evaluator.evaluate(params)
    print(f"Final accuracy: {final_metrics.overall:.1%}")
    return cycle.history, params


def save_campaign_report(results: list[CycleResult], output_path: Path) -> None:
    """Save campaign results to a JSON report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "campaign_summary": {
            "total_cycles": len(results),
            "committed": sum(1 for r in results if r.committed),
            "reverted": sum(1 for r in results if not r.committed),
            "start_accuracy": results[0].metrics_before.overall if results else 0,
            "final_accuracy": (
                results[-1].metrics_after.overall if results and results[-1].committed
                else results[-1].metrics_before.overall if results else 0
            ),
            "total_improvement": sum(r.accuracy_delta for r in results if r.committed),
        },
        "cycles": [r.to_dict() for r in results],
    }
    output_path.write_text(json.dumps(report, indent=2))


def load_campaign_report(path: Path) -> list[CycleResult]:
    """Load a campaign report from JSON."""
    data = json.loads(path.read_text())
    results = []
    for c in data["cycles"]:
        results.append(CycleResult(
            cycle_number=c["cycle_number"],
            hypothesis=c["hypothesis"],
            change_description=c["change_description"],
            metrics_before=AccuracyMetrics.from_dict(c["metrics_before"]),
            metrics_after=AccuracyMetrics.from_dict(c["metrics_after"]),
            accuracy_delta=c["accuracy_delta"],
            committed=c["committed"],
            timestamp=c.get("timestamp", ""),
            duration_seconds=c.get("duration_seconds", 0),
        ))
    return results
