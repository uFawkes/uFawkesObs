---
repo: uFawkes/uFawkesObs
suite: uFawkes
stance_type: observability-plane
owner: Phil Ruff
last_reviewed: 2026-12-28
next_review_due: 2027-03-28
review_cadence: quarterly
---

# AI Stance — uFawkesObs

This is the authoritative AI policy for `uFawkes/uFawkesObs`.

**Last reviewed:** 2026-12-28
**Next review due:** 2027-03-28 (quarterly)

---

## 1. Expectation of Use

AI is a routine part of how this repository is built and maintained. Agents
implement, and humans decide. AI output is never merged without human review, and
no agent merges its own work.

This repository is the **observability plane**: OpenTelemetry, Prometheus, Loki,
Tempo, Grafana and Alloy, run with Docker Compose. Merges to `main` can reach a
real machine, so a merge here is also a deployment decision.

## 2. Organizational Support

- `AGENTS.md` is the one policy file every agent loads. `CLAUDE.md`, `GEMINI.md`,
  `.cursorrules`, `.cursor/rules/AGENTS.md` and `.github/copilot-instructions.md`
  point to it.
- Four agents, `@planner`, `@builder`, `@verifier` and `@operator`, are in
  `.agents/agents/`, with 20 skills and nine commands beside them.
- **Feedback:** raise a concern about this policy, or a suspected breach of it, as
  a GitHub issue here with "AI stance" in the title. Report a breach on the pull
  request too.

What is checked today, and whether it stops a merge (read from the workflows and
the `main` ruleset on 2026-12-28):

| Check | Where | Stops a merge? |
| --- | --- | --- |
| Secrets (Gitleaks) | `Pre-flight` on every pull request, and the commit hook | Yes |
| Static analysis (Semgrep `p/ci`) | `Pre-flight`, push-stage hooks | Yes. It has no workflow of its own |
| This file's review date and shape | `Pre-flight`, `scripts/check-ai-stance.sh` | Yes |
| A `plan.md` for changes to code paths | `Artifact Chain` | Yes |
| Health of `main` | `Main CI Health` | Yes |
| Vulnerabilities in the repository (Trivy) | `Security` in `ci-quality.yml` | The check is required, but a finding does not fail it |
| Critical, fixable vulnerabilities in the images | `Scan Compose Images` in `ci-quality.yml` | No. It fails, but is not a required check |
| Secrets in history (Gitleaks, TruffleHog) and vulnerabilities (Trivy) | `Security Scanning` in `ci-pipeline.yml` | No. It fails the pipeline, but is not a required check |
| New dependencies | `Dependency Review` in `ci-pipeline.yml` | No. It fails the pipeline, but is not a required check |
| CodeQL | GitHub's default setup | No, it only reports |

Anything not in that table is not enforced.

## 3. Permitted Tools

| Tool | Version | Used for |
| --- | --- | --- |
| OpenCode | 2.6.5, in the `fawkes-space` 3.3.0 development image | Main development agent |
| OpenCode in GitHub comments (`/oc`) | 1.18.32, pinned in `opencode.yml` | Works on issues when a maintainer comments. Models: Qwen3 Coder and Nemotron 3 Ultra on NVIDIA, or Gemini 2.5 Flash |
| OpenCodeReview | 1.14.14, pinned in `ocr-review.yml` | Advisory pull request review. Model: Kimi K3.1 Pro on NVIDIA |
| Claude Code in CI | 2.1.281, pinned in `agent-evals.yml` | Weekly test of the agent guardrails |
| Claude Code | not pinned here; whichever version the person runs | Development, review, docs |
| Claude model | not pinned here; chosen per session | Used by Claude Code |
| GitHub Copilot | current (editor extension) | Code completion |

How a model is chosen: `docs/MODEL_POLICY.md`.

---

## 4. Three-Bucket Classification

### Prohibited

- Sending PII, credentials, customer data, or proprietary infrastructure
  configuration to any public AI model.
- Committing AI-generated code without `pre-commit run --all-files` passing.
- Bypassing branch protection rules, or an agent merging its own pull request.
- AI-generated security, compliance, or policy documents published without
  qualified human review.
- AI-authored changes to the agent setup without explicit human sign-off:
  `.claude/settings.json`, `.opencode/plugins/`, `.agents/commands/`, `.agents/agents/` or `.agents/skills/`.
  These files decide what every agent may do, and some of them run shell commands.
- Publishing an enforcement claim that this repository does not implement.
- Editing the secret-detection check to make a known-finding test pass.
- Merging AI-generated Prometheus alerting rules or Alertmanager routing without
  human review and a test case. Alerts reach real people.
- Sending telemetry data that contains PII to a public AI model.

### Permitted with Guardrails

| Use | Guardrail |
| --- | --- |
| AI-generated code merged to `main` | Human review required; pre-commit and the blocking checks in section 2 must pass |
| AI-assisted specs and designs | They follow `docs/ai-sdlc/<feature>/`: intent, then spec, then plan |
| AI-authored changes to agents, skills or commands | `scripts/check-harness-parity.sh` must pass, with human sign-off |
| AI-authored changes to hooks or the secret scanner | `scripts/test-check-secret-detection.sh` must pass |
| Agent sessions that change infrastructure | Evidence checked by `@verifier`; human approval before a merge that can deploy |
| AI-generated release notes and pull request text | Human review before publishing |
| AI-generated Grafana dashboards | A person checks that the queries return correct data on a running stack |
| AI-assisted OpenTelemetry Collector config | The unit tests in `tests/unit/` must pass |
| AI-generated documentation | Human review for accuracy; no invented versions or commands |
| Agent sessions in this repository | Load `AGENTS.md` first |

### Allowed

- AI-assisted code completion in any file outside the Prohibited scope.
- AI-generated first drafts of blog posts, dev.to articles, and LinkedIn posts.
- AI-assisted GitHub issue triage, labeling, and grouping.
- AI-generated test stubs, completed and verified by a human.
- Asking an AI tool to explain existing code, skills, or documentation.
- AI assistance in drafting this file, provided a human reviews and edits it.

## 5. Role Applicability

This stance applies to every human contributor and every AI agent working in this
repository, including CI automation and any agent added later.

Agents must:

1. Load `AGENTS.md` at session start, and confirm that this file exists.
2. Stop and ask for explicit human authorization before any action in the
   Prohibited list.
3. Report findings as evidence with a source, and never describe something as
   enforced unless section 2 says so.
4. Never suggest `chmod -R 777`. Point to `docs/production-hardening.md` instead.

Humans remain accountable for every merge, every release, and every quarterly
review of this document.
