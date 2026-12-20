---
scope: on_demand
description: "Activate when all automated gates and independent checks pass and you are deciding whether a task qualifies for bounded auto-release."
tier: evolvable
---

# Bounded Auto-Release & Closure Policy

1. **Eligible for auto-closure**: When all required gates (unit tests, build, contract checks, and independent review) pass and no unapproved deviations remain (or only pre-registered allowlisted deviations exist), complete closure and merge following branch lifecycle rules without redundant interruptions.
2. **Mandatory human pause**: Any unapproved deviation — especially factual/invariant conflicts, missing functionality, out-of-tolerance metrics, or non-converging failures — must halt and escalate with concrete evidence.
