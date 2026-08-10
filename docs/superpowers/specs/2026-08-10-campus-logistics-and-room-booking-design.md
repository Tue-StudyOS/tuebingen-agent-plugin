# Campus Logistics and Room Booking Design

Date: 2026-08-10
Status: approved design, pending written-spec review

## Goal

Expand the University of Tuebingen plugin with a coherent campus-logistics surface:

- richer Mensa detail;
- official buildings, addresses, maps, and coordinates;
- public University Library room/resource discovery and availability;
- inline campus cards;
- a future room-booking flow whose final mutation is possible only through explicit
  human interaction in the inline component.

The implementation remains source-backed and read-only in the first release. It must not
invent room availability, treat a building as a room, or imply that Alma authentication also
authenticates Anny.

## Current Evidence

The pinned `tue-api-wrapper` already exposes:

- five Tuebingen Mensa/cafeteria feeds with menu, prices, dietary markers, allergens,
  additives, address, page URL, and map URL;
- the official University building directory and individual building detail pages with
  address lines, map classification, marker text, latitude, and longitude;
- public Anny resources, resource detail, service configuration, date and interval
  availability, calendar events, and a non-mutating booking quote;
- no verified Anny login flow owned by this plugin and no booking-submission method.

A live check on 2026-08-10 returned 112 official building records. Anny returned only one
publicly visible University Library resource; member-only inventory cannot be promised until
its authentication contract is verified.

## Considered Approaches

### 1. Thin method-for-method pass-through

Expose every wrapper method as a separate MCP tool.

Advantages: minimal orchestration and direct parity with the wrapper.

Rejected because: it creates a large tool catalog, leaks transport-oriented identifiers into
ordinary prompts, and makes the agent choose among several overlapping availability methods.

### 2. Domain-oriented tools with thin structured records

Expose small search/detail pairs for food, buildings, and rooms. Keep upstream records intact,
apply only bounded selection and pagination, and let the agent combine results.

Advantages: discoverable tool contracts, bounded token use, limited plugin maintenance, and no
cross-source inference.

Selected.

### 3. One generic campus tool with an `action` argument

Use one tool for every search, detail, availability, and booking operation.

Rejected because: a broad tagged schema is harder for hosts and agents to inspect, weakens
per-operation annotations, and makes future app-only booking visibility less clear.

## Version 0.5 Scope

### Public tools

| Tool | Purpose | Important output |
| --- | --- | --- |
| `public_canteen` | Fetch one canteen for an optional date | menu lines, items, prices, dietary/allergen data, address and map URL |
| `public_buildings` | Search the official building directory | bounded matching records plus official area/map links |
| `public_building` | Fetch one selected official building path | address, building number, map label, coordinates, official URL |
| `public_room_resources` | Search publicly visible Anny resources | resource ID/slug, location, capacity/properties, services and visibility requirements |
| `public_room_resource` | Fetch one public Anny resource | full public resource detail and booking constraints |
| `public_room_availability` | Fetch start intervals for one resource/service/date | explicit upstream slot availability and quota fields |

All six tools are anonymous, read-only, idempotent, and open-world. Date arguments use ISO
`YYYY-MM-DD`; room times use `Europe/Berlin` unless the caller explicitly supplies another
valid IANA timezone supported by the wrapper.

`public_buildings` performs only case-insensitive matching over official title and area label,
then applies a hard result limit. It does not synthesize room numbers or route distances.

The existing `public_canteens` bulk tool remains for comparison across locations. The new
single-canteen tool avoids returning every menu when the user has already selected a location.

### Explicit exclusions

Version 0.5 does not add:

- room booking submission;
- an Anny bearer-token input or chat-visible credential parameter;
- member-only Anny inventory;
- room occupancy inferred from calendars;
- travel-time, nearest-location, or accessibility claims not present upstream;
- a fallback dataset when an upstream service is unavailable.

## Data and UI Flow

1. The agent calls the narrowest public search or detail tool.
2. The server calls the pinned wrapper in a worker thread.
3. The tool returns the existing source and retrieval-time envelope with bounded structured
   records; unfamiliar upstream fields remain serialized.
4. A dedicated campus MCP App renders:
   - Mensa location and menu cards;
   - building address/map/coordinate cards;
   - room resource and availability-slot cards.
5. Links open only through the host's vetted external-navigation API.

The widget receives no credentials and performs no mutation. Large or widget-only display
metadata belongs in tool-result `_meta`; model-useful facts remain in `structuredContent`.

## Future Booking Phase

Booking is a separate capability and release gate, not a hidden part of version 0.5.

Prerequisites:

1. Verify a supported Anny member authentication flow without asking for bearer tokens in chat.
2. Add independently revocable `rooms:read` and `rooms:book` scopes.
3. Add and test a real upstream submit contract in `tue-api-wrapper`; a quote is not a booking.
4. Define cancellation and duplicate-submission behavior from upstream evidence.

The booking flow will be:

1. A model-visible, read-only `prepare_room_booking` tool validates availability and obtains a
   fresh quote.
2. It returns the exact room, date/time, duration, price/rules, and an inline confirmation card.
3. A short-lived, single-use opaque intent is bound server-side to OAuth subject, resource,
   service, slot, quote, and expiry.
4. The intent value is delivered only in widget metadata, never in model-visible content.
5. The human clicks **Confirm booking**.
6. The widget calls `commit_room_booking`, declared destructive and app-only with
   `_meta.ui.visibility: ["app"]`.
7. The server atomically consumes the intent, rechecks the bound values and current
   availability, submits once, and returns the upstream receipt.

The model cannot see or call the commit tool and cannot obtain the intent. Prompt wording is
not treated as confirmation. A failed, expired, changed, or already-consumed intent fails
closed and requires a new preview.

## Errors and Privacy

- Upstream timeouts, changed contracts, unavailable slots, and member-only responses return
  structured errors; no stale or mock values are substituted.
- Raw authenticated HTML and Anny bearer tokens never become model-visible output or logs.
- Public tools do not create persistent user profiles or service sessions.
- A future room session uses an isolated encrypted namespace and is removed independently on
  disconnect, expiry, or scope revocation.
- External addresses, coordinates, menus, prices, and availability are labeled with source and
  retrieval time rather than presented as permanent facts.

## Testing and Release Gates

Implementation follows test-first development.

Required automated coverage:

- all six tools register with anonymous read-only annotations;
- inputs are forwarded to the correct wrapper method;
- building search is bounded and preserves official records;
- empty results remain empty rather than becoming inferred negatives;
- wrapper failures return the established structured error shape;
- the campus widget renders representative Mensa, building, room, nested-array, empty, and
  error payloads without `[object Object]`;
- plugin packaging and skill metadata include the new campus surface.

Release verification requires formatter, linter, type checker, full tests, package build,
dependency audit, plugin validation, skill validation, Docker build, live public smoke tests,
remote `main` SHA equality, and successful GitHub Actions CI.

The local development plugin is refreshed only after the pushed backend and tool catalog agree.

## Success Criteria

- A user can ask for a specific Mensa, building, or publicly visible room and receive bounded,
  source-backed structured data and an appropriate inline card.
- A user can inspect published room availability for a selected date without signing in when
  the upstream resource permits it.
- The plugin makes member-only limitations explicit.
- No booking can occur in version 0.5.
- A later booking release cannot be triggered by the model and requires a human click on an
  exact, fresh confirmation card.
