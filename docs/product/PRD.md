# PRD: Sdacha Queue (MVP)

Sources: [the owner's idea](idea.md), [owner decisions](owner-decisions.md) D-01…D-21, the reglament
in force [REG-QUEUE-2](../reglament/REG-QUEUE-2.md) (editions index —
[docs/reglament/README.md](../reglament/README.md)). Terms — [glossary](glossary.md).

The reglament sets the booking, cancellation and attendance rules. The PRD references its clauses and
does not repeat numbers where they are not needed for understanding. If the reglament changes, the
PRD is not edited: the specs and the checks are.

## 1. Goal and problems

Replace a shared spreadsheet for signing up to submit assignments with a service where:

- Simultaneous booking overwrites other people's rows → a slot is taken atomically: a second request
  for a taken slot is refused (REG-QUEUE-2 §3.3).
- One student takes three slots → at most one active booking per assignment (§3.2).
- Last-minute cancellations → self-cancellation closes 2 hours before the slot starts (§4.1–4.2).
- No-shows → attendance marking; after two no-shows, booking only through a teacher (§3.5, §5).
- A day schedule is needed → a list of the day's bookings for the host (§6.2–6.3).
- Assistants host too → a window has a host: a teacher or an assistant (§2.1, §2.3).

**MVP success criterion:** a teacher runs one week of submission sessions without a spreadsheet:
opens windows, students book and cancel on their own, an assistant sees their day schedule and marks
attendance.

## 2. Roles

- **Student** — see windows and slot occupancy, book, cancel their own booking, see their bookings.
  Cannot see who booked someone else's slot (§6.1) and cannot book after two no-shows (§3.5).
- **Assistant** — see the day schedule for their own windows, mark attendance in their windows,
  cancel bookings in their windows with a reason. Cannot open or cancel windows (§2.1, §2.5).
- **Teacher** — everything an assistant can, across all windows; open and cancel windows; book a
  student; correct attendance; lift the no-show restriction.

Signing in in the course version is picking a user from a list, no password (D-12). The server still
checks the current user's role on every operation.

## 3. Scenarios

1. **A teacher opens a window.** Thursday 15:00–18:00 MSK, 15-minute slots, assistant Petrov hosts →
   12 free slots.
2. **A student books.** Picks a window, a free slot and the assignment "HW-3". If they already hold an
   active booking for HW-3 — a refusal with an explanation.
3. **Two people at once for one slot.** One gets the booking, the other gets "the slot is already taken" and the
   current occupancy.
4. **A student cancels a booking.** Three hours before — allowed; exactly two hours before — allowed;
   1 h 59 min before — refused, with a hint to contact the host.
5. **An assistant opens the day schedule** and, after each slot starts, marks "attended" or "no-show".
6. **A second no-show.** The student is refused when trying to book; the teacher can book them or lift
   the restriction.
7. **A teacher cancels a window** (illness): all bookings of the window are cancelled with a reason
   and do not count as no-shows.

## 4. Functional requirements

### Windows and slots
- **FR-01.** A teacher creates a window: start and end date and time, slot length (15 minutes by
  default), host (a teacher or an assistant). — §2.1–2.3, D-06, D-07
- **FR-02.** The window length is a multiple of the slot length; otherwise the window is not created.
  The window is split into slots with no gaps. — §2.2
- **FR-03.** Booking a window is open right after it is created. — §2.4
- **FR-04.** A teacher cancels a window; the window's active bookings get the status "cancelled" with
  the reason "window cancelled" and do not count as no-shows. — §2.5

### Booking
- **FR-05.** A student books a free slot, naming an assignment from the course list. — §3.1, D-04
- **FR-06.** At most one active booking per student per assignment, for slots that have not started —
  both when booking themselves and through a teacher. After a cancellation or once the slot has
  started, they can book again. — §3.2, D-04, D-19
- **FR-07.** A slot holds at most one active booking; with simultaneous requests exactly one succeeds.
  — §3.3
- **FR-08.** Self-booking — if at least 2 hours remain before the slot starts, boundary inclusive. The
  time comes from the server. — §3.4, §1.2
- **FR-09.** A student with two or more no-shows in the course does not book themselves; a teacher
  books them. — §3.5, D-02

### Cancellation
- **FR-10.** A student cancels their own active booking if at least 2 hours remain before the slot
  starts, boundary inclusive. — §4.1
- **FR-11.** Otherwise — a refusal saying to contact the host or the teacher. — §4.2
- **FR-12.** A window host and a teacher cancel any active booking at any time, a reason being
  mandatory; that is not a no-show. — §4.3, D-17

### Attendance
- **FR-13.** After the slot starts, the window host marks attendance: "attended" or "no-show"; before
  the slot starts — a refusal. — §5.1
- **FR-14.** A teacher corrects the attendance mark. — §5.2
- **FR-15.** A student's no-show counter = the number of bookings marked "no-show"; cancelled
  bookings do not count. A teacher can reset the counter. — §5.3–5.4

### Viewing
- **FR-16.** A student sees windows, slot occupancy (free/taken) and their own bookings; they do
  not see other people's names. — §6.1, D-09
- **FR-17.** The day schedule: the day's slots, the student, the assignment, the status, attendance.
  An assistant — for their own windows, a teacher — for all. — §6.2–6.3

## 5. API operations (MVP, 12)

Contract — [`api/openapi.yaml`](../../api/openapi.yaml). The current user comes in the `X-User-Id`
header (course sign-in, D-12).

1. `GET /api/me` — anyone; the current user, role, no-show counter.
2. `GET /api/users` — anyone; the list of users for the course sign-in.
3. `GET /api/assignments` — anyone; the course assignments (FR-05).
4. `POST /api/windows` — teacher; create a window (FR-01–03).
5. `GET /api/windows` — anyone; windows for a period with slots and occupancy (FR-16).
6. `POST /api/windows/{windowId}/cancel` — teacher; cancel a window (FR-04).
7. `POST /api/bookings` — student or teacher; book a slot (FR-05–09).
8. `GET /api/bookings/my` — student; my bookings (FR-16).
9. `POST /api/bookings/{bookingId}/cancel` — student, host or teacher; cancel a booking (FR-10–12).
10. `PUT /api/bookings/{bookingId}/attendance` — host or teacher; mark or correct attendance
    (FR-13–14).
11. `GET /api/schedule/day` — assistant or teacher; the day schedule (FR-17).
12. `POST /api/students/{userId}/no-shows/reset` — teacher; reset the no-show counter (FR-15).

## 6. Out of MVP

Waiting list (D-13), a separate reschedule operation, notifications (D-17), grades, real
authorisation (D-12), multiple courses, delayed opening of booking.

## 7. Open questions

1. Is a change log needed (who cancelled a booking and when) to settle disputes? In the MVP only the
   latest cancellation reason is stored.
2. Can attendance be marked retroactively with no time limit (for example, a week later)?
3. Should a student see their no-show counter in advance, before a booking refusal? In the MVP — yes,
   via `GET /api/me`.
4. ~~Does the 2-hour threshold (§3.4) apply when a teacher books a student?~~ Closed by decision
   D-21: the threshold does not apply, but nobody books a slot that has started (`TOO_LATE`).
5. ~~Does an active booking whose slot has already started block a new booking for the assignment?~~
   Closed by decision D-19: it does not.

### Temporary closure of booking

**Pending owner review.** A teacher selects one window in the schedule and closes booking with
a reason. Students still see that window, its distinct “Booking closed” state and the reason.
They cannot book any of its slots. Reopening restores ordinary eligibility. The window is never
cancelled by this action. Bulk operations, notifications, approval flows and moves are out of scope.

FR-03 and FR-04 cover publication and cancellation (§2.4–2.5). Before implementation, the owner
must settle the following questions and record the applicable rule in the reglament or an
[owner decision](owner-decisions.md) consistent with it.

1. Which teachers may close and reopen which windows? Does a hosting assistant have either right?
   May a teacher still book on a student's behalf (§3.5, D-21)?
2. Is closing allowed with existing bookings or after the window starts? What happens to those
   bookings, cancellation rights, attendance and no-show counts under §4 and §5?
3. What happens on repeated requests, closure of a cancelled window, cancellation during closure
   and reopening after cancellation? What determines when the closure ends?
4. What makes a reason valid and safe to show students? Can it be edited, and what should be
   retained or returned after reopening?
5. Which refusal takes precedence when closure coincides with a taken slot, a time limit,
   an assignment conflict or a no-show restriction? See the [design review cases](../../design/state-map.md#7-window-booking-review).
