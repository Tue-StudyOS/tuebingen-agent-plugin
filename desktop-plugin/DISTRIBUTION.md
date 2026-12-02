# Distribution checklist

One shared runtime and skill. The root `plugin.json` and `mcp.json` follow
Agent Plugins 1.0; the Claude Code and legacy Codex overlays only describe how
to load the same launcher. Public use starts with no university account access.

## What this build is

A developer-preview source package, suitable for evaluation from a checkout
or ZIP when the official terms allow the intended access. The outer catalog
descriptors can be published through the Tue-StudyOS Git repository when
explicitly approved, with Sebastian Boehler as developer. That is not the same
as either platform's official directory. No releases, tags, or paid hosted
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
- Keep the desktop runtime's audit clean. Hosted service CI is separate.

[OpenAI desktop submission](https://developers.openai.com/plugins/deploy/desktop-only)
· [Claude Code distribution](https://code.claude.com/docs/en/plugins/publish)
