---
name: tuebingen-mail
description: Read an explicitly connected University of Tuebingen mailbox, folder summaries, and selected plain-text messages. Use only when the user asks about their University mail.
---

# Tuebingen Mail

University Mail is independently opt-in and read-only:

- `mail_mailboxes` lists folders and unread counts.
- `mail_mailbox` reads a bounded set of message summaries from one folder, optionally
  filtering by unread state, query, or sender.
- `mail_message` reads one explicitly selected UID as bounded plain text and attachment
  names.

Never ask for credentials in chat. Request `mail:read` and let the connector display the
University sign-in page. The IMAP session is memory-only, so a service restart requires Mail
to be connected again even when other services remain connected. Do not claim that a message
was sent, moved, deleted, marked read, or downloaded; those actions are not available.
