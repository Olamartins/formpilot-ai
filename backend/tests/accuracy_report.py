"""Print extraction accuracy over the dataset: python -m tests.accuracy_report"""
import os
import sys

os.environ.setdefault("ENVIRONMENT", "test")
from tests.test_accuracy import evaluate  # noqa: E402

if __name__ == "__main__":
    metrics, per_case = evaluate()
    print("Heuristic engine — synthetic dataset")
    for k, v in metrics.items():
        print(f"  {k:<30} {v:6.1%}")
    print()
    for name, d in per_case.items():
        print(f"  {name:<24} expected={d['expected']:<3} got={d['got']:<3} types_ok={d['type_ok']}")
    sys.exit(0)
