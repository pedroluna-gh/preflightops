# Checkout canary rehearsal

A team plans to send 5% of checkout traffic to a new retry configuration.
A duplicate payment is possible if a client retries a slow authorization.
The change record says `prod`. A shared catalog lists staging first. The
handoff contains one dashboard, a blank alert, a null validation step and
no rollback instructions.

This is a synthetic exercise. No deployment, payment, external ticket or
production telemetry is involved. The traffic fraction is scenario context.
PreflightOps evaluates the supplied evidence and does not measure traffic.

## Reproduce the review

With the locked test and app dependencies installed, run
`python -m pytest -q tests/test_checkout_handoff.py`. The test uses the
checkout example in this repository and exercises the engine, CLI, JSON
output and Streamlit app. In the app, use the same catalog and change
constructed by `handoff()`, then choose **Run Risk Assessment**.

| Input | Before the correction | Expected result from 0.5.0 |
| --- | --- | --- |
| Staging first, target `prod` | LOW 0 | CRITICAL 100, CLI exit 1 |
| Production first, target `prod` | LOW 25 | CRITICAL 100, CLI exit 1 |
| Staging first, target `production` | MEDIUM 50 | CRITICAL 100, CLI exit 1 |
| Production missing, duplicated or target null | A score was shown | Input error, CLI exit 2, no current score |
| Corrected plans and an unambiguous target | LOW 20 | MEDIUM 45, CLI exit 0 |

Production contributes 20 points and criticality 25. Missing rollback adds 30,
incomplete monitoring 20 and missing validation 15. The total of 110 is capped
at 100. The corrected plan removes only the last three findings. Risk scores
are rule weights, not estimated outage probabilities.

## On-call decision

Hold the first change. Have the payments team verify the previous image,
prepare the rollback and test the alert. In this example the team restores
`checkout-api:3.1.0` if errors exceed 1% for five minutes. Use a synthetic
checkout and reconcile each order against one authorization. Stop the canary
on any duplicate, even when the HTTP error rate looks healthy.

Before widening traffic, inspect actual latency, failed authorizations and
duplicate charges against the control group. Confirm that the on-call owner
can execute rollback. A populated alert field does not prove the alert is
firing or routed correctly. MEDIUM still requires human review.
