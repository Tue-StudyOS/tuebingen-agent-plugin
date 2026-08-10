---
name: tuebingen-course-discovery
description: Discover University of Tuebingen modules and courses across the public catalogue or a user's separately connected Alma, ILIAS, and Moodle services. Use for course search, comparison, and finding where an enrolled course appears.
---

# Tuebingen course discovery

Choose exactly one source first:

- `public_course_discovery` searches published Alma module and course information and
  requires no account.
- `alma_course_discovery` adds the connected user's Alma courses and current lectures.
- `ilias_course_discovery` searches only the connected user's ILIAS memberships.
- `moodle_course_discovery` searches only the connected user's Moodle courses.

Request only the private scope needed for the user's question. Never ask for University
credentials in chat; let the connector open its authorization page. Private discovery is
computed for the request and is not written to a shared course index. Preserve source,
module code, term, instructors, score, and match reason. Treat missing results as “not found
in this source,” not proof that a course does not exist.
