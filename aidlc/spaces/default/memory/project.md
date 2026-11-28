# Project-Level Rules

> Project-specific specialisation and corrections. Loaded after `org.md` and
> `team.md` as strict-additive guidance.
> Populated by practices-discovery and the self-learning loop.
>
> Use sparingly: most teams don't need a project layer. Reach for it
> only when this specific project needs stable, durable guidance beyond the
> team practice (for example, package-specific release checks or an additional
> regression suite for a legacy component).

## Way of Working

Qovery hackathon (one day, small team, possibly solo). Speed over ceremony.
- Work directly on `main`; short-lived branches only if more than one person codes. Commit small and often, push at least every hour.
- The app must stay deployable at all times. Never leave `main` broken.
- **Integration branch**: main

<!-- Project-specific specialisation. Example: -->
<!-- This monorepo requires package-scoped branch names and a package owner -->
<!-- review in addition to the team's normal merge policy. -->
<!-- A project that merges into another branch than team.md names says so on its own line, read before team.md's: -->
<!-- - **Integration branch**: develop -->

## Walking Skeleton

Always build a deployed walking skeleton first: one thin end-to-end path (UI or API call -> Claude on Bedrock -> response) running on Qovery before adding features.

<!-- Project-specific specialisation. Example: -->
<!-- The walking skeleton must exercise the legacy service adapter as well -->
<!-- as the new service boundary. -->

## Testing Posture

Hackathon posture: minimal. Test only the core demo path and anything that calls Bedrock (one smoke test). No coverage floor. Existing tests must stay green. Never spend time on exhaustive tests.

<!-- Project-specific specialisation. -->

## Guard Policy

<!-- Project-specific. Mode: strict, relaxed, or off. Strict here holds for every intent, whatever one person asks in chat; relaxed or off here applies to every intent whose policy came from its scope, unless the person sets another; changing this line changes it. A section under the retired Change Control heading, written by an earlier release, is still read. -->

## Deployment

Deploy target is Qovery (shared Amazon EKS cluster, one project per team), deployed from the Git repository. The app needs a Dockerfile (or a buildpack-compatible layout), listens on `$PORT`, and exposes a health endpoint. Config and secrets are Qovery environment variables, never committed. Deploy early, redeploy often.

<!-- Project-specific specialisation. -->

## Code Style

Use the stack's default formatter and linter; do not debate style. Prefer boring, well-known libraries. Prefer the smallest solution that demos well.

<!-- Project-specific specialisation. -->

## Tech Stack

UNDECIDED. Choose at the start of the event, record it here as `DECIDED:` in the Decided section, then do not revisit. Fixed regardless of stack:
- LLM: Claude Sonnet and Claude Haiku on Amazon Bedrock (both accept images). Use Haiku for development and bulk calls, Sonnet for the demo path.
- Embeddings: Amazon Titan on Bedrock.
- Budget: USD 150 of Bedrock per team. Avoid loops, retries without limits, and huge prompts.
- Hosting: Qovery. Source: GitHub.

<!-- Technology choices locked for this project. -->

## Decided

<!-- Decisions made in earlier stages that should not be re-asked. -->
<!-- Format: DECIDED: [decision] (Stage [slug], [date]) -->

## Scope Overrides

<!-- Custom scope rules for this project. -->

## Forbidden

- NEVER commit secrets, API keys, `.env` files, or AWS credentials (affirmed hackathon)
- NEVER call Bedrock in an unbounded loop or without a max token limit (affirmed hackathon)
- NEVER add a feature that is not on the demo path before the demo path works end to end (affirmed hackathon)

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - NEVER [behavior] (affirmed [date]) -->
<!-- Example: - NEVER throw exceptions across service layer boundaries (affirmed 2026-05-17) -->

## Mandated

- ALWAYS read Bedrock config (region, model IDs, key) from environment variables (affirmed hackathon)
- ALWAYS keep `.env.example` current with every variable the app needs (affirmed hackathon)
- ALWAYS keep a working README run section: how to run locally and how it is deployed (affirmed hackathon)
- ALWAYS prefer asking for a decision over silently choosing when the choice is hard to undo (affirmed hackathon)

<!-- Populated by practices-discovery affirmation gate. -->
<!-- Format: - ALWAYS [behavior] (affirmed [date]) -->
<!-- Example: - ALWAYS use Result<T,E> for fallible operations in service layer (affirmed 2026-05-17) -->

## Corrections

<!-- Project-specific corrections from human feedback. -->
<!-- Format: NEVER/ALWAYS [behavior] (learned [date]) -->
