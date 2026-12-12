PRIORITY = ["escalated", "pending_approval", "clarify", "denied", "answered"]


def classify(name, result):
    outcome = result.get("outcome")
    if outcome is None:                # INVALID_ARGUMENTS / UNKNOWN_TOOL
        return None
    if outcome == "pending_approval" and not name.startswith("propose_"):
        outcome = "answered"           # a successful read is just an answer
    return outcome, result.get("code")


def derive(calls):
    found = [c for c in (classify(n, r) for n, r in calls) if c]
    if not found:
        return "clarify", "NO_ACTION"
    for level in PRIORITY:
        for outcome, code in found:
            if outcome == level:
                return outcome, code