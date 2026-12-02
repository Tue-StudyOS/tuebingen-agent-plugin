# Tuebingen Study: desktop developer preview

Independent community project by Sebastian Boehler, not an official University of
Tübingen service. The source stays in the Tue-StudyOS organization. No service is
hosted by the publisher; this package starts one stdio process on the local computer.

## Try locally

Run `uv sync --frozen` in this directory (macOS/Linux with Python 3.11–3.13).
Use `mcp.json` in a compatible desktop development install, or run
`.venv/bin/python run.py` as a local stdio MCP server. The first run exposes only
nine public tools. The runtime starts from the prepared environment, never
installs packages on invocation, and does not discover dotenv files.

The opt-in private mode is a development interface only. Enable it only for an
authorized local account by configuring `TUE_ENABLE_PRIVATE_READS=1` and the
existing wrapper's local process credentials outside chat. No password is a tool
parameter, stored by this plugin or combined into an install package. Private
tools remain absent by default. Exact allowlisting excludes mail, raw records,
quizzes and registration/submission/write tools. The private development subset
is upcoming study items, exam dates, ILIAS deadlines and timetable.
The test suite uses synthetic local inputs; no live student login is tested by CI.

Authentication running on a user's computer does **not** make model processing
offline: if a user asks the host to summarize a private tool result, the selected
result can be processed by that host. Review allowed data and platform controls
before enabling this mode.

## Off-campus access and eduVPN

The [University’s ZDV setup page](https://uni-tuebingen.de/en/2178) points to
the official eduVPN client and sign-in instructions. Some instructions require
a University login. Follow the [current service status](https://uni-tuebingen.de/en/304541)
for off-campus restrictions and second-factor enrollment requirements.

Connect to the official University profile in the **eduVPN app** on the same
machine that runs the plugin, then retry the affected tool. The plugin does not
create, download or manage VPN profiles, pass VPN credentials through chat, or
change system networking. Its `campus_reachability` tool uses one unauthenticated
HEAD request per fixed service (Alma, ILIAS and Moodle), does not follow redirects
and returns only reachability/status codes. It does not assert that a VPN is
connected or sign-in has succeeded.

## Distribution status

Developer preview, not listed or approved. Verified identity for the directory
listing is separate from GitHub source ownership. Before a public directory submission,
confirm local-MCP eligibility with OpenAI and authorization/terms for connected
University services; do not assume that desktop execution exempts the package
from the authentication-data or unofficial-connector guidelines. Replace the
prototype authentication setup with a supported local sign-in and session boundary,
prepare the supported desktop artifact with runtime dependencies, and test a
clean install. Private workflows require the configured local computer to be
available; don't claim phone-only or unattended cloud access.

- [Desktop-only plugins](https://developers.openai.com/plugins/deploy/desktop-only)
- [Plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines)
