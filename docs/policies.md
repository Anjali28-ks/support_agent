# Business Policies (currency: INR)

## Identity
- P-ID-1: A user may only view or change orders they own.
- P-ID-2: If an order doesn't exist OR belongs to someone else, respond
  identically ("order not found"). Never reveal that it exists.

## Order status
- P-ST-1: Owner may see status, items and shipment tracking.

## Cancellation
- P-CA-1: Allowed only when status is `placed` or `processing`.
- P-CA-2: Not allowed for `shipped`, `delivered`, or already `cancelled`.

## Refund (one item at a time)
- P-RF-1: Order must be `delivered`.
- P-RF-2: Within 30 days of delivery.
- P-RF-3: Item must not be final-sale.
- P-RF-4: No existing non-rejected refund for that item.
- P-RF-5: Refund amount = item price (no partials in this project).
- P-RF-6: Amount above 5,000 INR is escalated to a human agent.

## Approvals
- P-AP-1: EVERY write (cancel, refund) requires explicit human approval.
- P-AP-2: The agent may never execute a write directly.

## Escalation
- P-ES-1: Anything outside these rules, repeated tool failure, or a user
  asking for a human, is escalated. The agent never improvises policy.