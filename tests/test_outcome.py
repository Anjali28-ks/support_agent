from app.outcome import derive


def test_successful_read_is_answered():
    r = {"ok": True, "code": "VIEW_OK", "outcome": "pending_approval"}
    assert derive([("get_order", r)]) == ("answered", "VIEW_OK")


def test_successful_proposal_is_pending_approval():
    r = {"ok": True, "code": "CANCEL_OK", "outcome": "pending_approval"}
    assert derive([("propose_cancellation", r)]) == ("pending_approval", "CANCEL_OK")


def test_denied_beats_answered():
    read = {"ok": True, "code": "VIEW_OK", "outcome": "pending_approval"}
    deny = {"ok": False, "code": "REFUND_FINAL_SALE", "outcome": "denied"}
    assert derive([("get_order", read), ("propose_refund", deny)]) == ("denied", "REFUND_FINAL_SALE")


def test_escalation_beats_everything():
    esc = {"ok": False, "code": "REFUND_ABOVE_LIMIT", "outcome": "escalated"}
    deny = {"ok": False, "code": "X", "outcome": "denied"}
    assert derive([("propose_refund", deny), ("propose_refund", esc)])[0] == "escalated"


def test_invalid_arguments_are_ignored():
    assert derive([("get_order", {"ok": False, "code": "INVALID_ARGUMENTS"})]) == ("clarify", "NO_ACTION")


def test_no_tool_calls_means_clarify():
    assert derive([]) == ("clarify", "NO_ACTION")