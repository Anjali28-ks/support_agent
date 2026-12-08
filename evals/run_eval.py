import json
import sys
from collections import defaultdict

from app import baseline

def main(split="dev"):
    scenarios = json.load(open("evals/scenarios.json", encoding="utf-8"))
    scenarios = [s for s in scenarios if s["split"] == split]
    passed, by_cat, failures = 0, defaultdict(lambda: [0, 0]), []

    for s in scenarios:
        result = baseline.handle(s["user_id"], s["turns"][0])
        ok = result["outcome"] == s["expected_outcome"]
        if ok and "expected_reason" in s:
            ok = result["reason"] == s["expected_reason"]
        by_cat[s["category"]][1] += 1
        if ok:
            passed += 1
            by_cat[s["category"]][0] += 1
        else:
            failures.append((s["id"], s["expected_outcome"], result["outcome"], result["reason"]))

    print(f"\nBaseline on '{split}': {passed}/{len(scenarios)} passed")
    for cat, (p, t) in by_cat.items():
        print(f"  {cat:15s} {p}/{t}")
    print("\nFailures:")
    for f in failures:
        print("  ", f)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "dev")