# Distribution checklist

One shared runtime and skill. The root `plugin.json` and `mcp.json` follow
Agent Plugins 1.0; the Claude Code and legacy Codex overlays only describe how
to load the same launcher. Public use starts with no university account access.

## What this build is

A developer-preview source package, suitable for evaluation from a checkout
or ZIP when the official terms allow the intended access. The repository catalogs allow local
installation through Tue-StudyOS, with Sebastian Boehler as developer. This is
not the same as either platform's official directory. No releases, tags, or paid hosted
runtime are needed to try the local package.

## Verification before wider use

- Use a clean install in both supported desktop clients and confirm the exact
  public tool count, optional private scope and missing-VPN guidance.
- Review whether the intended University service access is authorized and which
  sign-in methods are supported. Do not distribute the private development
  credential path as a finished authentication solution.
- OpenAI: confirm desktop-local MCP submission eligibility, applicable rules
  on third-party integrations and credential handling, verified developer
  identity, and supported packaging of runtime dependencies.
- Anthropic: validate the package and confirm which surfaces support local
  stdio. Submission to Anthropic's directory is distinct from a Git marketplace.
- Use only a permitted test account for end-to-end live authentication, including
  service reachability off campus and session expiry. Do not use student records
  as directory demo data.
- Keep the desktop runtime's audit clean. The retired hosted implementation is on the archive branch.

[OpenAI desktop submission](https://developers.openai.com/plugins/deploy/desktop-only)
· [Claude Code distribution](https://code.claude.com/docs/en/plugins/publish)

## Publisher handoff

The sources, license, local runtime, desktop privacy/terms metadata, icon and
installation instructions are in this repository. Developer identity, submission and
approval are independent of GitHub. Do not list the preview as University-approved
or claim that private sign-in, cloud execution or mobile-only operation were validated.

- **Claude:** use [Anthropic's developer portal](https://claude.ai/directory/manage)
  to start an official directory submission, subject to eligibility and review.
- **OpenAI:** use the [plugin submission instructions](https://developers.openai.com/plugins/deploy/submission)
  after confirming the organization is eligible for desktop-local MCP and reviewing
  the authentication and final bundle requirements.
