---
name: tuebingen-academic-progress
description: Read evidence-backed University of Tuebingen Alma grades, exams, passed credits, enrolments, and timetables. Use for questions about current credits, semester workload, grades, passed modules, registrations, or personal schedules.
---

# Tuebingen academic progress

1. Call `alma_connection_status` before personal-data requests.
2. If disconnected, give the returned browser connection link. Never ask the user to paste a username, password, cookie, token, or portal response into chat.
3. Use `alma_academic_progress` for earned-credit totals, `alma_exams` for grades and pass states, `alma_enrolments` for registrations, and `alma_timetable` for personal schedules.
4. Treat Alma fields as evidence. Never infer a grade or pass state from a title, timetable entry, enrolment, credit value, or earlier conversation.
5. State when a value is missing, unreleased, or ambiguous. Distinguish explicitly passed credits from enrolled or planned credits.
6. Cite the returned source, retrieval time, term, and evidence records when explaining derived totals.

All tools are read-only. Do not substitute local files, environment credentials, wrapper installations, or remembered results when a tool fails.
