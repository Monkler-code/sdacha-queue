# State map: API → component → text and action

The bridge between designer and developer. One row of the map = one observable state of the
[`api/openapi.yaml`](../api/openapi.yaml) response. The developer picks a component variant only by
this map; if an API response matches no row, that is a defect of the design or of the contract, not a
reason to improvise.

Refusal texts reference clauses of [REG-QUEUE-2](../docs/reglament/REG-QUEUE-2.md). The screen shows
MSK time; the API uses UTC. `{…}` — a value substituted from the data.

## 1. Slots (`GET /api/windows` → `Window.slots[]`)

- `Window.status = cancelled` — the whole `WindowHeader` in the `cancelled` variant, no grid is shown;
  caption “Window cancelled” and the reason from its bookings; no action.
- `taken = false`, `bookable = true` — variant `free`, caption “Free”, the action is to select
  it (radio button).
- the same, selected by the user — `selected`, “Selected”, button “Book {HH:MM}”.
- `taken = true`, `mine = false` — `taken`, “Taken”, no action (`disabled`).
- `mine = true` — `mine`, caption “Yours: {Assignment.title}” (the assignment comes from
  `GET /api/bookings/my` by `slotId`); no action, a link to the booking card.
- `taken = false`, `bookable = false` — `closed`, “Booking closed”; no action, the legend says “Less
  than 2 hours to the start” (§3.4).
- after `409 SLOT_TAKEN` on this slot — `lost` (taken and a red outline), “Just taken”;
  re-read the window and drop the selection.

## 2. My bookings (`GET /api/bookings/my` → `Booking`)

- `status = active`, `cancellable = true` — `active`, text “You can cancel on your own until
  {startsAt − 2 h}.”, action “Cancel booking” → confirm in the card: “Yes, cancel” / “Keep”.
- `status = active`, `cancellable = false`, the slot has not started — `active-late`, text “Less than
  2 hours before the start — you cannot cancel on your own. Contact the host ({host}) or a teacher.”
  (§4.2); the button is `aria-disabled` + `aria-describedby` on the text.
- `status = cancelled` — `cancelled`, text “Cancelled: “{cancelReason}”. It does not count as a
  no-show.” (§2.5, §4.3), no action; with a null reason — “You cancelled the booking. It does not
  count as a no-show.”
- the slot is past, `attendance = attended` — `past`, mark “Attended”.
- the slot is past, `attendance = no_show` — `past`, mark “No-show” and “No-shows in the course:
  {noShowCount} of 2 allowed for self-booking.” (§3.5, §5.3).
- the slot is past, `attendance = null` — `past`, “Awaiting the host's mark”.

## 3. Day schedule (`GET /api/schedule/day` → `DayEntry`)

- `booking = null` — `empty`, “Free”.
- `booking.status = cancelled` — `cancelled`, the name is struck through, “Cancelled” + “{cancelReason}
  · not a no-show”.
- active, the slot has not started — `upcoming`, “Marking opens after {HH:MM}”; action “Cancel…” → a
  reason field (mandatory, §4.3).
- active, the slot is running (`startsAt ≤ now < endsAt`) — `now`, the row is highlighted and marked
  “· now”; action — the “Attended / No-show” segment.
- active, the slot is past, `attendance = null` — `due`, “Passed”; the “Attended / No-show” segment.
- `attendance ≠ null`, the user is an assistant — `marked` (read-only), “Attendance is already
  marked — only a teacher can correct it.” (§5.2), the segment is `disabled`.
- `attendance ≠ null`, the user is a teacher — `marked`, the segment is active (correction).

## 4. Errors (`Error.code`) → `Banner`

The banner variant is chosen by `code`; the heading and text come from here, not from the server's
`message`. The last line of the banner is the code itself and the reglament clause, in a small
monospace font.

- 409 `SLOT_TAKEN` (booking) — `warn` banner, heading “Slot {HH:MM} was just taken”: “While you
  were choosing, another student booked it. The grid has been refreshed — pick another slot.” (§3.3).
  Action: re-read the window, the slot → `lost`.
- 409 `ASSIGNMENT_ALREADY_BOOKED` (booking) — `warn`, “You are already booked for “{Assignment.title}””:
  “Your booking — {date}, {HH:MM}. One assignment can have only one active booking. To submit at
  {new time}, cancel the booking at {HH:MM} first.” (§3.2). Action: “Go to the booking at {HH:MM}”
  (focus the card).
- 409 `TOO_LATE` (booking) — `warn`, “Less than 2 hours before the slot”: “You can no longer book on
  your own. Contact the host or a teacher.” (§3.4). Action: re-read the window.
- 409 `TOO_LATE` (cancellation) — `warn`, “You can no longer cancel on your own”: “Less than 2 hours
  before the start. Contact the host ({host}) or a teacher.” (§4.2). Action: re-read my bookings →
  `active-late`.
- 403 `NO_SHOW_LIMIT` (booking) — `error`, “Self-booking is closed”: “You have {noShowCount} no-shows.
  A teacher can book you; they can also lift the restriction.” (§3.5, §5.4).
- 409 `WINDOW_CANCELLED` (booking) — `warn`, “Window cancelled”: “Booking in this window is not
  possible. Choose another window.” (§2.5). Action: re-read the windows.
- 409 `BOOKING_NOT_ACTIVE` (cancellation, attendance) — `info`, “The booking is already cancelled”:
  “The list has been refreshed.” Action: re-read.
- 409 `SLOT_NOT_STARTED` (attendance) — `info`, “The slot has not started yet”: “Attendance can be
  marked after {HH:MM}.” (§5.1).
- 409 `ATTENDANCE_ALREADY_SET` (attendance) — `info`, “The mark is already set”: “A teacher can
  correct it.” (§5.2). Action: the segment → read-only.
- 409 `ATTENDANCE_ALREADY_SET` (cancellation) — `info`, “Attendance is marked — the booking is not
  cancelled”: “A teacher can correct the mark in the day schedule.” (§5.2, D-20). Action: re-read the
  schedule.
- 422 `REASON_REQUIRED` (cancellation by the host) — a field error with no heading, “Give a reason —
  the student will see it.” (§4.3). Action: focus the field.
- 422 `WINDOW_NOT_DIVISIBLE` (creating a window) — a field error with no heading, “The window length
  must be a multiple of the slot length.” (§2.2). Action: focus “Ends at”.
- 422 `VALIDATION_ERROR` (any form) — a form-level error, “Check the form fields”. Action: show field
  errors.
- 403 `FORBIDDEN` (any) — `error`, “Not enough permissions”: “This action is not available to you.”
- 401 `UNKNOWN_USER` (any) — no banner. Action: go to the user selection screen.
- 404 `NOT_FOUND` (any) — `warn`, “Booking or window not found”: “They may have been deleted. The
  list has been refreshed.” Action: re-read.
- 500 `INTERNAL` or network (any) — `error`, “Could not save”: “The server did not respond. Your
  choice is kept on screen — try again.” Action: “Try again”.
- 201 `Booking` (booking) — `success`, “You are booked: {date}, {HH:MM}”: “{Assignment.title} ·
  hosted by {host}. You can cancel until {startsAt − 2 h}.” Action: refresh the grid and “My
  bookings”.

## 5. What the contract is missing (handed to the developer)

> **Resolved** in contract 0.2.0 by the change
> `openspec/changes/archive/2026-11-30-add-availability-flags`: items 1–2 — the fields
> `Slot.bookable`/`blockReason`, `Booking.cancellable`/`cancelBlockReason` and the `X-Server-Time`
> header. Below is the original finding, left unedited.

Found while checking the screens against `api/openapi.yaml` v0.1.0. The design shows these states, but
the contract does not serve them:

1. **A slot “Booking closed” cannot be told from a free one.** `Slot` has only `taken` and `mine`, and
   the response carries no server time. Without it the client would compute the threshold by the
   browser clock — exactly what the reglament forbids (§1.2: the moment of the check is the server
   time). Proposal: `Slot.bookable: boolean` (the server accounts for §3.4 and §3.5) and a
   `serverTime` header or field in the responses.
2. **“Can cancel until 15:00” / “too late to cancel” cannot be derived from `Booking`.** Proposal:
   `Booking.cancellable: boolean` for the current user (§4.1–4.3).
3. **“Hosted by Ilya Petrov”** needs a separate `GET /api/users` and a join by `hostId` — acceptable,
   but worth writing explicitly into the frontend tasks.

Until items 1–2 are decided, the frontend does **not** show closed/late in advance: the slot looks
free, and the refusal arrives as `409 TOO_LATE` and is shown by a banner from section 4. That works,
but it is the worst option for the user.

## 6. Loading data

While there is no response, the surface shows loading rather than emptiness: for a student a skeleton
grid of 12 slots (`aria-busy`), for the day schedule — “Loading the day schedule…”, for user
selection — “Loading the user list…”.

Failed to load (network or 5xx) — an `error` `Banner` headed “The server did not respond” with a “Try
again” button; the link at the bottom of the banner is `INTERNAL · network or 5xx`. Each surface has
its own text: the user list — “Could not load the user list.”; the course assignments — “Could not
load the course assignments.”; windows and my bookings — “Could not load the windows and your
bookings.”; the day schedule — “Could not load the day schedule.”.

Empty states: for a student — “No windows this week. A teacher publishes windows in advance — check
back later”; in the day schedule — “No windows on this day”.

## 7. Window booking review

**Pending [owner answers](../docs/product/PRD.md#temporary-closure-of-booking) and API design.**
These are review cases for the two screens, outside the current response map. The “closed” chip
in section 1 conflates several refusals. Neither that chip nor a grid with zero bookable slots
establishes that a teacher closed booking.

| Case to show in the mockups | Evidence required before UI implementation |
| --- | --- |
| Teacher, day schedule | Select by `windowId`. Show close with reason, validation, failure and reopen on that window. Identify the source of state and permissions after reload. Keep booking cancellation separate. |
| Student, closure | Show the window header with “Booking closed”, a distinct non-colour cue and the teacher's reason from window data, even with no bookings. Disable selection and submission. |
| Occupancy and other refusals | Compare with `taken`, `mine`, `TOO_LATE` and `NO_SHOW_LIMIT`. Only the time case warrants the two-hour legend. Show closure independently of the winning slot refusal. Respect §6.1. |
| Cancelled window | Keep “Window cancelled” and its existing treatment distinct. Never source the closure reason from `Booking.cancelReason` or `Error.message`. |
| Selection predates closure | Show the server refusal and refreshed window. Clear the invalid selection without the “Just taken” treatment for a closure refusal. |
| Reopened | Remove the closure notice. Read fresh server flags for each slot. Compare an eligible slot with one still blocked. |

Map approved cases to actual fields, error codes, variants, copy and actions in sections 1, 3 and 4.
Check both `screens/student.html` and `screens/teacher-day.html` at 390 and 1280 px, including a
long reason and keyboard access. Stop if a visible state cannot be recovered from a server response.
