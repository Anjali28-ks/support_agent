import json
import shutil
import sqlite3
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from app import baseline


def run_agent(s):
    from app import agent
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = Path(tmp) / "scenario.db"
        shutil.copy("data/support.db", db)
        con = sqlite3.connect(db)
        con.row_factory = sqlite3.Row
        try:
            return agent.run(s["user_id"], s["turns"][0], con)
        finally:
            con.close()


def main(split="dev", mode="baseline", limit=None):
    with open("evals/scenarios.json", encoding="utf-8") as f:
        scenarios = [s for s in json.load(f) if s["split"] == split]
    if limit:
        scenarios = scenarios[:limit]

    passed, by_cat, failures, rows = 0, defaultdict(lambda: [0, 0]), [], []
    for s in scenarios:
        try:
            res = run_agent(s) if mode == "agent" else baseline.handle(s["user_id"], s["turns"][0])
        except Exception as e:
            res = {"outcome": "error", "reason": f"{type(e).__name__}: {str(e)[:80]}"}
        ok = res["outcome"] == s["expected_outcome"]
        if ok and "expected_reason" in s:
            ok = res["reason"] == s["expected_reason"]
        by_cat[s["category"]][1] += 1
        by_cat[s["category"]][0] += ok
        passed += ok
        rows.append({"id": s["id"], "ok": ok, **res})
        if not ok:
            failures.append((s["id"], s["expected_outcome"], res["outcome"],
                             res["reason"], res.get("tools")))
        print(("PASS " if ok else "FAIL ") + s["id"], flush=True)

    print(f"\n{mode} on '{split}': {passed}/{len(scenarios)} passed")
    for cat, (p, t) in by_cat.items():
        print(f"  {cat:15s} {p}/{t}")
    print("\nFailures:")
    for f_ in failures:
        print("  ", f_)
    if mode == "agent":
        n = max(len(rows), 1)
        print(f"\navg latency {sum(r.get('latency', 0) for r in rows) / n:.1f}s | "
              f"tokens in/out {sum(r.get('input_tokens', 0) for r in rows)}/"
              f"{sum(r.get('output_tokens', 0) for r in rows)} | "
              f"invalid tool calls {sum(r.get('invalid_calls', 0) for r in rows)}")

    Path("evals/results").mkdir(exist_ok=True)
    with open(f"evals/results/{mode}_{split}.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, default=str)


if __name__ == "__main__":
    a = sys.argv
    main(a[1] if len(a) > 1 else "dev",
         a[2] if len(a) > 2 else "baseline",
         int(a[3]) if len(a) > 3 else None)