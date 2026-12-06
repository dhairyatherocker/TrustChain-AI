# Judge demo | Three minutes

**Opening (0:00–0:20):** "An AI decision can be accurate yet impossible to audit. TrustChain AI makes each simulated decision explain what it used, what it doubts, and what changed after an outcome."

**Clean case (0:20–0:50):** Open Decision explorer → Clean application. Show approval, probability vs confidence, selected claims, document hashes and exact log-odds contributions. Click Evidence graph; inspect a claim.

**Conflict case (0:50–1:20):** Click Income conflict. Show referral, verified bank income over inflated self-declaration, missing employer letter and the confidence penalty. Emphasize that uncertainty changes the action instead of being hidden.

**Policy case (1:20–1:35):** Click Policy override. Show that high model probability is not sufficient when a hard demo constraint fails.

**Learning (1:35–2:25):** Click Unreliable broker → Reveal simulated outcome & learn. Explain the sensitivity values and verified source error. Learning Lab → reset if a clean experiment is needed (reset removes demo traces), then Run 6 × 100. Show broker trust, calibration curves, coverage and actual measured limitations. The 200-case holdout is never used to learn. If reset was used, run another clean case before audit demonstration.

**Tamper proof (2:25–2:50):** Audit ledger → Verify chain → Tamper test (copy). It changes a copy and identifies the broken link without damaging the live ledger. The test suite separately edits the actual SQLite test record and detects it.

**Close (2:50–3:00):** "We provide inspectable predictions, policy-aware decisions, trace integrity and feedback-driven learning without relying on an LLM to audit itself. Real deployment needs governance, external anchoring and real-data validation."

## Suggested 7-slide pitch outline
1. Problem: bare prediction cannot answer why or whether the evidence was trustworthy.
2. Solution: evidence → conflict/missing → probability/policy/confidence → trace → outcome → learning.
3. Architecture: FastAPI, NetworkX, scikit-learn, SQLite, browser UI.
4. Explainability: show actual conflict trace and contribution formula; highlight claim IDs.
5. Integrity: SHA-256 chain, original vs tampered verification; explain trust boundary.
6. Evaluation: 2,000 historical, 600 feedback, 200 holdout; actual results from report, with coverage and missed targets.
7. Impact and roadmap: review workflows, evidence traceability, authentication, real data, fairness and human review.

## Viva questions
| Question | Answer |
|---|---|
| Why not an LLM for decisions? | A deterministic model and explicit rules are easier to reproduce and audit. No external API dependency. |
| Why logistic regression? | Its logit is exactly decomposable into intercept plus feature contributions. |
| Confidence vs probability? | Probability estimates repayment in the synthetic distribution; confidence discounts it for poor evidence. |
| Why multiplicative confidence? | Any weak factor reduces trust instead of being masked by a strong factor. |
| Why graph instead of a table? | Links claims to evidence, source, policy and decision and preserves contradictions. |
| What is Beta-Bernoulli learning? | Prior and verified success/failure counts yield posterior mean a/(a+b). |
| Does default prove fraud? | No. Source trust is updated only with independently verified fields. |
| What does ablation show? | Model sensitivity when a claim is removed/re-resolved, not causal proof. |
| Why is chain not blockchain? | Single local append-only log with hash links, no consensus or distributed trust. |
| Can a privileged attacker rewrite it? | Yes if they replace the whole chain and head. External signed anchors would strengthen it. |
| Why a separate holdout? | To evaluate without learning from test labels. |
| Why does accuracy miss target? | Hard policy can reject loans that would repay; repayment is stochastic; auto decisions cover only a subset. |
| Is this production-ready? | No; synthetic data, no authentication, no actual underwriting use, and no real-data fairness validation. |

## Submission checklist
- Run startup and local browser flow on your laptop; run tests.
- Read technical report, evaluation JSON and sample trace; customize your slides with measured numbers only.
- Record your own demo video and show a clean initial state plus learning results.
- Disclose any AI assistance in accordance with your competition rules and be ready to explain every module.
