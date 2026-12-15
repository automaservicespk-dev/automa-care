# Local synthetic Health Map

The debug Health Map displays the owner's manually recorded appointment notes
and today's synthetic reminders in chronological UTC order. Notes can be
cancelled or deleted. Creating a note requires explicit consent. A planned
note does not confirm a booking or contact a healthcare provider.

Appointment labels, dates, times and statuses are encrypted with an
account-derived key. Identifiers and consent metadata remain visible in
SQLite. Deleting a profile removes its notes and records consent revocation.
Only the authenticated profile owner can access the map or modify notes.
The map has no location collection, device connection, medical monitoring,
external scheduling or notifications.

The [HL7 FHIR Appointment documentation](https://hl7.org/fhir/appointment.html)
informed the distinction between proposed and confirmed appointments. This
local note format does not implement FHIR exchange. Real scheduling and
device integrations require separately reviewed consent, security,
interoperability and clinical safety controls.

Backend tests cover invalid dates, access isolation, encrypted storage,
cancellation, deletion, map ordering and database upgrades. A Flutter
widget test covers consent and cancellation.
