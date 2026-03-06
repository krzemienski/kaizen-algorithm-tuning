# Kaizen Algorithm Tuning

> Plan-Do-Check-Act loops with sequential thinking turned empirical guessing into systematic algorithm improvement.

12 Kaizen cycles took a video transition detection algorithm from 78% to 97% accuracy in one week. The PDCA framework enforces single-change-per-cycle discipline, automatic revert on regression, and hypothesis-driven improvement against a ground truth corpus. Built for the yt-transition-shorts-detector pipeline across 1,263 Claude Code sessions.

## Architecture

```mermaid
graph LR
    P[PLAN<br/>Analyze failures<br/>by type] --> D[DO<br/>Single parameter<br/>change]
    D --> C[CHECK<br/>Full ground truth<br/>evaluation]
    C --> A[ACT<br/>Keep if improved<br/>Revert if not]
    A -->|Next cycle| P
    C -->|Metrics| M[Cycle History<br/>+ Drift Report]
```

## Quick Start

```bash
pip install -e .
kaizen --ground-truth data/corpus.json --target-accuracy 0.95 --max-cycles 20
```

## Usage

```python
from kaizen_algorithm_tuning.core import PDCACycle, AccuracyMetrics

# Initialize with your detector and ground truth
cycle = PDCACycle(detector=my_detector, ground_truth=corpus)

# Run a single PDCA cycle
current_metrics = corpus.evaluate(my_detector)
hypothesis = cycle.plan(current_metrics)
change = cycle.do(hypothesis)
metrics_after = cycle.check()
result = cycle.act(current_metrics, metrics_after, hypothesis, change)

print(f"Cycle: {result.accuracy_delta:+.1%} [{'COMMITTED' if result.committed else 'REVERTED'}]")
```

Or run an entire campaign:

```python
from kaizen_algorithm_tuning.core import run_kaizen_campaign

results = run_kaizen_campaign(
    detector=my_detector,
    ground_truth=corpus,
    max_cycles=20,
    target_accuracy=0.95,
)
```

## The 12-Cycle Progression

| Cycle | Before | After | Delta | Focus |
|-------|--------|-------|-------|-------|
| 1 | 78.2% | 79.8% | +1.6pp | Hard cut pixel delta threshold |
| 2 | 79.8% | 82.1% | +2.3pp | Dissolve luminance window size |
| 3 | 82.1% | 84.5% | +2.4pp | Wipe edge detection false positives |
| 4 | 84.5% | 87.3% | +2.8pp | Temporal window isolation |
| 5 | 87.3% | 87.1% | -0.2pp | REVERTED |
| 6 | 87.1% | 89.3% | +2.2pp | Dissolve window extension |
| 7 | 89.3% | 92.4% | +3.1pp | Sigmoid kernel for dissolves |
| 8 | 92.4% | 93.1% | +0.7pp | Motion vector guard |
| 9 | 93.1% | 94.2% | +1.1pp | Hard cut sub-pixel interpolation |
| 10 | 94.2% | 94.0% | -0.2pp | REVERTED |
| 11 | 94.0% | 95.8% | +1.8pp | Wipe directional classifier |
| 12 | 95.8% | 97.1% | +1.3pp | Scene boundary disambiguation |

## From the Blog

This is the companion repo for [Agentic Development #13: 12 Kaizen Cycles Took My Algorithm from 78% to 97% Accuracy](https://agenticdevelopment.com/posts/post-13-pdca-algorithm-tuning).

## License

MIT
