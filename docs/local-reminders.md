# Local synthetic reminders

The debug workspace supports manually created daily reminders and a daily count
summary. The owner must explicitly consent for each reminder. Labels must use
the synthetic identifier format. Times use UTC, and each day rolls over at
midnight UTC. A reminder becomes due at its configured minute. Owners may
record a self-reported done or skipped mark and correct it during the same day.
The application never infers whether medication was taken.

The API encrypts schedule labels, times and mark values using a separate
account-derived AES-GCM key. Profile identifiers, reminder identifiers, mark
dates and consent audit metadata remain visible in the database. Deleting a
reminder or revoking its profile removes its schedule and marks. Consent
grant and revoke metadata is retained. The profile owner alone can access
these endpoints. The daily summary contains counts only.

This prototype has no background notifications, dosing instructions, medication
verification, treatment changes or caregiver alert delivery. It requires the
loopback development server and synthetic data. Production use requires
independent privacy, clinical safety, identity, retention and device review.

Implementation references include the [Python UTC datetime documentation](https://docs.python.org/3/library/datetime.html)
and [SQLite foreign key documentation](https://www.sqlite.org/foreignkeys.html).
Tests cover consent, isolation, encryption, date rollover, deletion, migration
and the mobile consent workflow.
