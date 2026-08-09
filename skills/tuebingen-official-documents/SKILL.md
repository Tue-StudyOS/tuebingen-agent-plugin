---
name: tuebingen-official-documents
description: List and retrieve explicitly selected official University of Tuebingen Alma reports such as a Transcript of Records or enrolment report. Use when a user asks whether a document exists in Alma or asks to download one.
---

# Tuebingen official documents

1. Call `alma_connection_status`; if disconnected, provide its secure browser link and never request credentials in chat.
2. Call `alma_list_documents` and show the exact labels and kinds returned by Alma.
3. Require an explicit document choice before calling `alma_get_document`. A prior general question about grades or credits is not document-download consent.
4. Return the fetched PDF resource and metadata. Do not expose or repeat upstream signed URLs.
5. If the document is absent, say so and suggest refreshing the list. Do not synthesize a transcript from exam rows.

Document access is read-only. Do not automatically fetch PDFs for summaries or daily briefs.
