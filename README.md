# Tuebingen Study: desktop developer preview

Independent community project by Sebastian Boehler, not an official University of
Tübingen service. The source stays in the Tue-StudyOS organization. No service is
hosted by the publisher; this package starts one stdio process on the local computer.

## Install the developer preview

Requires macOS or Linux, Python on PATH, Git, and [uv](https://docs.astral.sh/uv/).
Clone or unpack this exact version and explicitly prepare its pinned local runtime
from the repository root:

```sh
python3 launch.py --prepare
```

Preparation resolves the checked-in lock into a user-local environment. It does
not touch university accounts, and installing or launching the plugin never
installs packages. Repeat preparation when an update changes the lockfile.

**Claude Code 2.1.328 or newer** (from the Tue-StudyOS repo marketplace):

```text
/plugin install tuebingen-study-desktop --marketplace Tue-StudyOS/tuebingen-agent-plugin
```

For a one-session local test from the checkout:

```sh
claude --plugin-dir "$PWD"
```

**Codex / ChatGPT desktop local execution**, using the same GitHub marketplace:

```sh
codex plugin marketplace add Tue-StudyOS/tuebingen-agent-plugin --ref main
codex plugin add tuebingen-study-desktop@tue-studyos
```

The OpenAI configuration is the portable Agent Plugins 1.0 package. Claude
Code uses a thin compatibility manifest; both use the same skills and launcher.
The runtime starts with nine public tools and does not discover dotenv files.

The opt-in private mode is a development interface only. Enable it only for an
authorized local account by configuring `TUE_ENABLE_PRIVATE_READS=1` and the
existing wrapper's local process credentials outside chat. No password is a tool
parameter, stored by this plugin or combined into an install package. Private
tools remain absent by default. Exact allowlisting excludes mail, raw records,
quiz questions and answer or submission actions, and all registration/write
tools. The private development subset is upcoming study items, exam dates,
ILIAS deadlines and quiz status, and timetable.

`ilias_quiz_status` reads one quiz by its ILIAS test object `ref_id`. It returns
a link, the ILIAS opening and closing labels, and whether a completed attempt
is recorded. A hidden count is not zero, and an attempt is not a grade or
confirmation of exam eligibility. Use the course's published deadline if it is
earlier than the ILIAS availability window. The tool does not open an attempt
or read, save, or submit answers.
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

Get the [official eduVPN app](https://app.eduvpn.org/), choose Universität
Tübingen and sign in with MFA on the same machine that runs the plugin. Retry
the affected tool after connecting. The [direct ZDV eduVPN portal](https://eduvpn.zdv.uni-tuebingen.de/)
is also available for user-managed access. The portal may offer configurations
for supported VPN clients after sign-in; which ones Tübingen offers was not verified. The plugin does not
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

The previous hosted implementation is preserved on the [archive branch](https://github.com/Tue-StudyOS/tuebingen-agent-plugin/tree/archive/hosted-mcp). It is not part of this package.
