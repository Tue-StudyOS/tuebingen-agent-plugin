# Tuebingen Agent Plugin

An independent, open-source Agent Plugin for public and authenticated,
read-only University of Tuebingen workflows in ChatGPT, Codex, and other
compatible agent clients.

> [!IMPORTANT]
> This community project is not an official service of the University of
> Tuebingen. University names and service names identify interoperable systems;
> they do not imply endorsement.

## Project status

The v0.1 product and architecture design is ready for review. Implementation
starts after the written specification is approved.

- Public tools will work without an account.
- Private Alma tools will use hosted OAuth account linking and short-lived
  server-side sessions.
- University passwords will never be entered into an agent conversation or
  persisted by v0.1.
- Every v0.1 capability is read-only.

Read the [v0.1 design specification](docs/superpowers/specs/2026-08-09-tuebingen-agent-plugin-design.md)
for the exact feature, data, security, deployment, and testing boundaries.

## Planned v0.1 capabilities

Public module, lecture, event, canteen, seat, and TIMMS search will be available
anonymously. An independently linked Alma connection will add timetable,
academic progress, examinations, enrolments, and official-document access.

ILIAS, Moodle, university mail, persistent university sessions, custom in-chat
UI, and all write actions are deliberately outside v0.1.

## License

Licensed under the [Apache License 2.0](LICENSE).
