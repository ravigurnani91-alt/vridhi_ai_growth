# Claude + Vridhi integration setup

## Repository
- Repository: ravigurnani91-alt/vridhi_ai_growth
- Workflow: .github/workflows/claude.yml
- Claude instructions: /CLAUDE.md
- Authentication: Anthropic Workload Identity Federation (GitHub Actions OIDC)
- GitHub integration: official Claude GitHub App (owner-confirmed as installed)

## Required GitHub Actions repository variables

In Settings → Secrets and variables → Actions → Variables, create:

| Variable | Value |
|---|---|
| ANTHROPIC_ORGANIZATION_ID | Anthropic organization ID |
| ANTHROPIC_SERVICE_ACCOUNT_ID | Vridhi-specific service account ID (svac_...) |
| ANTHROPIC_FEDERATION_RULE_ID | Vridhi-specific federation rule ID (fdrl_...) |
| ANTHROPIC_WORKSPACE_ID | Workspace ID (wrkspc_...), if the rule targets a specific workspace |

These are identifiers, not API credentials. Do not create ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN for this WIF workflow. Do not reuse the DoubleCheck federation rule: it is scoped to a different repository.

## Anthropic Console configuration

Use Console → Settings → Workload identity → Connect workload → GitHub Actions.

- Issuer URL: https://token.actions.githubusercontent.com
- JWKS source: discovery
- Create a dedicated service account for Vridhi and add it to the intended workspace.
- Create a dedicated federation rule targeting that service account.
- Match repository identity to ravigurnani91-alt/vridhi_ai_growth.
- Audience: https://api.anthropic.com
- Scope: workspace:developer (or the minimum scope required by the selected workflow).
- Token lifetime: 600 seconds is sufficient for the standard setup; increase only if required by documented workflow behavior.
- Restrict the rule to this repository and this workflow. Where supported, match repository_owner=ravigurnani91-alt and workflow_ref=ravigurnani91-alt/vridhi_ai_growth/.github/workflows/claude.yml@refs/heads/main. Ensure the rule's subject matching supports the selected event types; GitHub's OIDC subject differs by event. Do not broaden trust to unrelated repositories.
- Do not use the DoubleCheck rule or service account unless deliberately reviewed and re-scoped.

## First activation test

1. Add the four repository variables above (workspace variable only if applicable).
2. Confirm the federation rule permits the workflow's OIDC subject for a manual workflow_dispatch on main.
3. Open Actions → Claude Code Assistant → Run workflow on main.
4. Use this prompt: "Perform the Vridhi baseline audit defined in CLAUDE.md. Audit only. Do not modify files, create commits, merge, or deploy. Report findings with evidence."
5. Confirm the run authenticates successfully and returns an audit. If it fails, inspect the Actions log for the specific missing variable, OIDC claim mismatch, workspace membership, or GitHub App permission.

## Safety
- The workflow grants write permissions to Claude so it can prepare pull requests. Only trusted repository collaborators can trigger it via @claude comments.
- Never grant Claude permission to merge or deploy automatically.
- Keep main protected and require human review before merge.
- Review every generated diff and workflow log. Never paste tokens into issues or chat.
- This workflow is a bootstrap integration. Extend triggers only after the manual OIDC test passes.
