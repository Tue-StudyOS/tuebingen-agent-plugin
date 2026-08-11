---
name: tuebingen-academic-progress
description: Read evidence-backed University of Tuebingen Alma grades, exams, passed credits, enrolments, and timetables. Use for questions about current credits, semester workload, grades, passed modules, registrations, or personal schedules.
---

# Tuebingen academic progress

1. Call `alma_connection_status` before personal-data requests.
2. If disconnected, give the returned browser connection link. Never ask the user to paste a username, password, cookie, token, or portal response into chat.
3. Select only the data tools the request needs. Use `alma_academic_progress` for
   evidence-backed credit summaries, `alma_exams` for lossless exam records,
   `alma_enrolments` for registrations, and `alma_timetable` for personal schedules.
   Omit `term_label` for the current timetable; pass it only when the user explicitly
   requests a named term. Call `alma_profile` only when the user requests account or role
   context, or when role changes the requested workflow. Use `alma_study_planner` for the
   published planning view and `alma_course_catalog` for the linked course tree; never
   count either as passed-credit evidence.
4. Treat Alma fields as evidence. Never infer a grade or pass state from a title, timetable entry, enrolment, credit value, or earlier conversation.
5. State when a value is missing, unreleased, or ambiguous. `earned_credits: null`
   means the returned records do not establish an earned-credit total; it does not mean zero.
   Distinguish `verified_passed_credits` from aggregate account credits and from enrolled
   or planned credits.
6. Cite the returned source, retrieval time, term, and evidence records when explaining derived totals.
7. Route official-report discovery through `alma_list_documents` and fetch only an
   explicitly selected report with `alma_get_document`.

All tools are read-only. Do not substitute local files, environment credentials, wrapper installations, or remembered results when a tool fails.
