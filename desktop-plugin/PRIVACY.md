# Tuebingen Study desktop developer preview: privacy

This independent preview runs its university requests through a local process.
Sebastian Boehler does not operate a server for this package, and the package
does not send usage telemetry to the publisher. Explicit runtime preparation
downloads pinned code and dependencies from GitHub and the package index.

Public queries contact the relevant University or Studierendenwerk service.
The VPN check sends unauthenticated HEAD requests only. The package does not
provision VPN access or intercept sign-in.

The private **development mode** is off by default. When explicitly enabled,
the local wrapper authenticates to university services using credentials
supplied locally, outside chat. Do not copy credentials, cookies, or student
records into an issue, a marketplace configuration, or chat. The plugin does
not store passwords. Selected tool results can be processed or retained by the
chosen AI host under its policies; local execution does not mean local model
inference. Users can disable private mode or remove the plugin at any time.

Report issues without personal records or credentials through
[GitHub Issues](https://github.com/Tue-StudyOS/tuebingen-agent-plugin/issues).
