# TrustChain AI | Technical report
**Problem:** SNH-AI-05 — Self-Auditing AI Decision Engine  
**Domain:** simulated loan applications | **Status:** runnable research prototype

## Abstract
TrustChain AI investigates how an automated decision can be traced to its evidence, explain its uncertainty, enforce explicit constraints, and learn from later observed outcomes. It combines a logistic risk scorer, typed evidence claims with provenance, a NetworkX evidence graph, deterministic conflict resolution, a multiplicative confidence mechanism, a configurable policy layer, and a SHA-256 hash-linked ledger. The feedback engine estimates claim influence by ablation, distinguishes verified source errors from mere outcome disagreement, updates Bayesian source trust and refits probability calibration. A seed-controlled synthetic experiment compares the approach against a last-write-wins baseline using a held-out dataset.

## Problem and novelty
A bare classifier output does not expose whether a claim was stale, contested, missing, or contradicted by policy. Our solution preserves both selected and discarded evidence, separates predicted repayment probability from evidence-adjusted confidence, and keeps prior decisions unchanged when learning occurs. The novel project contribution is their integration into a closed-loop, inspectable decision workflow, not a claim that the individual algorithms are new.

## Algorithms
1. Normalize structured evidence into claims. Hash each source payload with canonical JSON; record source ID, document ID, received timestamp, observed timestamp and extraction quality.
2. Score each claim: source reliability × exp(-age/(3 × source stale-days)) × verifiability × extraction quality. For each canonical field, select the highest scoring claim. Preserve all alternatives and detect relative numeric differences greater than 15%, stale evidence, source trust disagreement, logical inconsistency and policy-versus-model disagreement.
3. Find required missing/degraded slots from YAML. Apply hard rules to fresh selected evidence; missing hard-rule inputs require referral. Hard failures override the model.
4. Standardize six numeric features and use logistic regression. The raw logit is the intercept plus the sum of coefficient × standardized feature. Derived features map to the income and debt claims; missing numeric features use documented defaults, visibly marked as imputation.
5. Calibrate raw repayment probability using a logistic mapping of the raw logit. Initial mapping is identity. Refit on the last 300 labeled outcomes after at least 30 observations and both classes are present.
6. Compute `confidence = max(p,1-p) × weighted evidence reliability × (1-conflict penalty) × (1-missing penalty)`. Conflict penalty cap 0.50, missing cap 0.40. Absolute feature contributions weight source resolution scores. Default referral threshold 0.60; policy hard failures take precedence.
7. Seal the complete trace, including snapshots, version numbers, graph and previous hash. Verify every link and compare against persisted head/count. Append outcome separately; never alter the sealed record.
8. Attribution removes each selected claim and re-resolves evidence with the original registry and calibrator snapshot. Alternative conflict selections and verified counterfactual values are evaluated. A taxonomy labels source, conflict resolution, missing info, calibration, policy, model or irreducible errors (and no-error/override cases). Deltas are sensitivity evidence, not causal proof.
9. Source learning uses verified field values: one Beta-Bernoulli observation per source per application. Source counts decay by 0.98 per feedback batch. No verified evidence means no source trust update. Calibration can still update from observed repayment labels. Threshold tuning is bounded; policy changes are flagged for human review.

## Experiment protocol
- 2,000 generated historical applications: 1,500 training, 500 validation.
- Six separate feedback batches of 100 each, seed 42; generator selects one scenario per application (32% clean, 15% income conflict, 10% missing employer letter, 8% stale report, 30% broker including 65% erroneous among broker cases, 5% policy case).
- Fixed 200-case holdout generated with seed 1000042; evaluate it at round 0 and after every round; never train or update on its labels.
- Baseline uses identical scorer but last-write-wins evidence, no policy, conflict handling, referral or calibration. Accuracy comparisons are not apples-to-apples because the baseline has 100% coverage and ignores policy.
- ECE uses ten equal-width probability bins; Brier is mean squared probability error. Auto accuracy uses approve/decline compared with repayment on non-referred cases. Policy declines that would have repaid count as mismatches under this simplified metric. High-confidence error measures model label mismatch among cases with confidence >= 0.8, with denominator reported. Outcome of a declined loan is available only because the simulation generates counterfactual labels.

## Measured results (seed 42, 200 holdout cases)
| Metric | Initial | After 6 rounds | Naive baseline | Blueprint target |
|---|---:|---:|---:|---|
| Expected calibration error | 0.1209 | 0.0528 | 0.1314 | < 0.05 |
| Brier score | 0.1947 | 0.1544 | 0.1977 | Lower is better |
| Auto-decision accuracy | 0.6978 | 0.6978 | 0.7550 | > 85% |
| Decision coverage | 0.6950 | 0.6950 | 1.0000 | Report |
| High-confidence model error | 0.0588 | 0.0333 | 0.2114 | < 5% |
| High-confidence sample count | 17 | 30 | 123 | Report |
| Broker reliability | 0.600 | 0.327 | N/A | Toward 0.35 |

Validation ROC-AUC: **0.892**. Injected income mismatch detection precision and recall: **100% / 100%**. Missing employer-slot recall: **100%**. Trace completeness: **100%**. All 600 simulated decision links verified. Pipeline latency median 0.37 ms, p95 0.61 ms (excludes HTTP/DB; environment-specific).

Calibration and Brier improve substantially relative to initial and baseline results. Source reliability approaches the injected broker accuracy. The final ECE is slightly above the 0.05 target, and auto-decision accuracy does **not** reach 85%; baseline auto accuracy is higher but applies no policy/referral. High-confidence model errors decrease with a smaller qualifying denominator. Conflict metrics refer specifically to injected income mismatches and missing employment slots, not all five conflict types. Attribution classification is tested on controlled cases, but population-level attribution accuracy is not reported because an injected evidence fault need not cause a prediction error. These are results on synthetic data, not claims of real-world performance.

## Requirements traceability
| Blueprint requirement | Implemented evidence |
|---|---|
| Identify evidence and provenance | Claims, document hashes, timestamps, graph, JSON |
| Conflicts and missing information | Five conflict categories, selected alternatives, gap penalties |
| Confidence mechanism | Four factors, decision bands, calibration plot |
| Reasoning path | Exact logit contributions, policy and resolution steps |
| Machine-readable trace | Sealed JSON export with hashes, snapshots, model version |
| Outcome comparison | Recorded separately, probability Brier and labels |
| Error attribution | Claim ablation, alternative probabilities, taxonomy |
| Learning | Bayesian source reliability, rolling calibration, bounded referral tuning |
| Audit integrity | Chain + stored head/count; test edits live test SQLite, UI edits copy |
| Reproducibility | Seeded data, tests, scripts, local web app |

## Security and deployment limitations
Local sandbox assumes trusted operator. No login, production access controls, encryption, PII handling, source authentication, external chain anchoring, fairness assessment, or real lending approval. SHA-256 detects unauthorized changes relative to a trusted head; it cannot prevent a fully privileged attacker from rewriting all data and head. Outcome and attribution records are separate but not themselves hash-linked. Model/calibrator parameters and policy results are preserved in traces; complete old model binaries and old config versions are not archived. Raw structured JSON ingestion only; the optional document parser and LLM are omitted. Browser navigation was blocked in the execution environment; frontend JavaScript syntax checked, REST API and backend integration tested, visual/UI interaction still needs local verification. Docker/Windows launch scripts are included but not executed here.

## Next steps
Validate on appropriate permissioned datasets; incorporate human review and feedback governance; add external signed ledger anchoring and source authentication; test fairness across legally appropriate cohorts; expand attribution evaluation and domain adapters; implement real document ingestion with rigorous extraction validation.
