---
scope: always
description: "Highest-priority guardrail whenever factual accuracy, core domain invariants, or authoritative specs conflict with assumptions."
tier: stable
---

# Factuality Baseline & Conflict Pause

1. **Ground every claim in verified facts**: Core invariants, API contracts, numerical constants, and test results must be backed by real files or command output. Never fabricate metrics or claim unverified passes.
2. **Treat reference mismatches as real defects**: Inspect local code first (units, edge cases, initial state, environment config). Once a real conflict is confirmed, never silently deviate and never copy a known error.
3. **Log conflicts and pause for human sign-off**: Record the mismatch, authoritative source, and options before proceeding on high-risk or ambiguous decisions.
