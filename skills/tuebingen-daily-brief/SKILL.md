---
name: tuebingen-daily-brief
description: Build a source-labelled daily University of Tuebingen brief from public campus information and only the private services the user explicitly includes.
---

# Tuebingen daily brief

Compose a brief without creating a second routing owner for the underlying tools:

1. Use today in the user's local timezone unless they request another date or horizon.
2. Follow `$tuebingen-campus-discovery` for relevant public lectures, events, talks,
   canteens, rooms, or occupancy. Fetch only categories that improve the requested brief.
3. Follow `$tuebingen-academic-progress` for a personal timetable when Alma is relevant.
4. Follow `$tuebingen-learning-services` for ILIAS tasks or deadlines and Moodle calendar
   items. Query each service independently and only when its information is relevant.
5. Follow `$tuebingen-mail` only when the user explicitly includes Mail in this brief.
   A generic request for a daily overview is not consent to read the mailbox.
6. Do not fetch official documents or PPI archives for a daily brief. Those workflows
   require an explicit item choice and are not background context.
7. Preserve each record's source and retrieval time. Deduplicate only clearly identical
   events, retain conflicting upstream values, and label unavailable or disconnected
   services instead of substituting remembered or fabricated data.

Return active blockers first, then today's timeline, the next seven days when requested,
and optional public campus context. Keep private details out of the brief unless they are
needed for the user's stated goal.
