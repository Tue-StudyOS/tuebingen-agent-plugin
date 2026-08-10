# Publication dossier

This dossier prepares the repository for a personal, clearly unofficial submission. It does not
claim University authorization and must not be treated as evidence that public-directory policy
requirements have been satisfied.

## Listing copy

- **Name:** Uni Tuebingen StudyOS
- **Publisher:** Sebastian Boehler
- **Category:** Education
- **Short description:** Unofficial campus and study-service reads
- **Long description:** An unofficial community connector for public Tuebingen campus
  information and independently linked, read-only Alma, ILIAS, Moodle, Mail, and PPI data.
- **Website:** <https://github.com/Tue-StudyOS/tuebingen-agent-plugin>
- **Support:** <https://github.com/Tue-StudyOS/tuebingen-agent-plugin/blob/main/SUPPORT.md>
- **Privacy:** <https://github.com/Tue-StudyOS/tuebingen-agent-plugin/blob/main/PRIVACY.md>
- **Terms:** <https://github.com/Tue-StudyOS/tuebingen-agent-plugin/blob/main/TERMS.md>
- **Initial availability:** Germany

Recommended initial release notes:

> Initial read-only release of Uni Tuebingen StudyOS. It combines anonymous campus, course, room,
> canteen, event, Talks, TIMMS, and Praxisportal discovery with independently authorized Alma,
> ILIAS, Moodle, University Mail, and PPI reads. The connector never exposes passwords, cookies,
> OAuth tokens, portal HTML, or hidden mutation state to the model.

## Source-complete controls

- Every MCP tool advertises `readOnlyHint: true`, `openWorldHint: false`, and
  `destructiveHint: false`. No published tool changes external state.
- OAuth scopes and upstream sessions are isolated by service.
- Credentials are accepted only by the TLS authorization page, never as tool arguments or chat
  content; submitted passwords are discarded after upstream authentication.
- The domain challenge is served as plain text from
  `/.well-known/openai-apps-challenge` only when `OPENAI_APPS_CHALLENGE` is configured.
- UI resource CSP metadata allows only the configured service origin and no third-party assets.
- Listing metadata, original logo assets, privacy, terms, support, reviewer cases, and a generic
  single-host deployment are included in the repository.

## Deployment handoff

1. Allocate a stable public hostname and point its DNS records at the server.
2. Copy `deploy/.env.production.example` to an untracked `.env.production`, replace the example
   host, and generate a new 32-byte state encryption key.
3. Start the single-instance service:

   ```bash
   docker compose --env-file deploy/.env.production -f deploy/compose.yaml up -d --build
   ```

4. Verify `/healthz`, OAuth metadata, DCR, PKCE authorization, token refresh/revocation, and a
   public MCP tool from outside the server's network.
5. Write the exact production endpoint into the bundle and every skill dependency:

   ```bash
   uv run python scripts/configure_plugin_endpoint.py https://studyos.example.edu/mcp
   ```

6. Set the exact domain token issued by the submission portal as
   `OPENAI_APPS_CHALLENGE`, restart the service, and verify that the well-known route returns only
   that token.
7. Run the complete verification suite in `README.md`, then execute every reviewer case on each
   supported ChatGPT and Codex surface.

The committed `https://plugin.example/mcp` value is deliberately non-routable. It prevents a
stale development host from being presented as production. Do not submit or distribute the
bundle until step 5 has replaced it with the live endpoint.

## External approval gates

The code cannot satisfy these gates on its own:

- The publisher needs verified individual identity and Apps Management write permission in the
  OpenAI organization used for submission.
- OpenAI's current guidelines state that unofficial connectors to third-party services cannot be
  approved and classify passwords as restricted authentication data. A personal disclaimer does
  not remove this blocker. Obtain University authorization and an acceptable University-operated
  or explicitly review-approved authentication arrangement before public-directory submission.
- Reviewers need dedicated Alma, ILIAS, Moodle, Mail, and PPI accounts that work from the public
  internet without MFA, email confirmation, SMS, or private-network access.
- The production hostname, privacy/terms/support URLs, and publisher identity must match the final
  submission. If the University takes over operation, update all four together and resubmit the
  reviewed metadata.

Until those gates are resolved, the correct distribution status is local development or an
authorized private pilot—not a public Plugins Directory listing.

## Submission references

- [Submit plugins](https://developers.openai.com/plugins/deploy/submission)
- [Plugin guidelines](https://developers.openai.com/plugins/app-guidelines)
- [MCP server review requirements](https://developers.openai.com/plugins/deploy/app-review)
