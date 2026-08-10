---
name: tuebingen-learning-services
description: Read University of Tuebingen ILIAS navigation, memberships, tasks, forums, exercises, assignments and selected content, plus Moodle dashboards, categories, calendars, courses, grades, messages, and notifications. Use for personal course activity, materials, deadlines, learning-platform grades, or cross-service study planning; use public TIMMS tools for recording discovery.
---

# Tuebingen learning services

Use only the service needed for the request:

- Call `ilias_root` or `ilias_memberships` before selecting an ILIAS course,
  `ilias_tasks` for the current task overview, and `ilias_assignment_deadlines` for
  bounded deadline collection. Use `ilias_content`, `ilias_forum_topics`,
  `ilias_exercise_assignments`, or `ilias_course_assignments` only with a target
  returned by ILIAS.
- Call `moodle_dashboard` for a compact overview, `moodle_calendar` for a bounded
  date window, `moodle_courses` before selecting a course, `moodle_course` for one
  course, `moodle_categories` for course discovery, and `moodle_grades`,
  `moodle_messages`, or `moodle_notifications` only when explicitly relevant.
- Use `public_timms_search`, then `public_timms_recording` or `public_timms_browse`,
  for public recordings without requesting authentication.

Let the host present OAuth when a private service is not connected. Never request
credentials, cookies, or tokens in chat. ILIAS and Moodle are independently scoped;
do not connect or query the other service merely because one is available.

Preserve returned records and upstream status fields. Do not infer submission state,
completion, pass state, or grade from a title, credit value, enrolment, or absence.
For multi-service plans, state the source and retrieval time of each record, merge only
after retrieval, and label conflicts or missing data explicitly.

All tools in this skill are read-only. Do not enrol, submit, message, or modify content.
