# Scheduled in-app notices and wellness check-ins

The debug app can display synthetic notices while the scheduled-notices screen is open. It polls the authenticated local API every 30 seconds in the foreground. It stops polling when the app is paused or the screen is closed. It does not deliver Android system notifications, background alerts or push messages.

## Owner notices

From Synthetic reminders, open Scheduled notices. Choose a UTC summary time and explicitly consent. Due reminders and the daily summary appear as generic notices. Dismissal is recorded for the current UTC day. Revoking notices removes the preference and receipts. Reminder labels and health details are omitted from notices.

## Care Circle notices

An owner can set a daily UTC notice time for an active share. The recipient must separately opt in from the share screen. Changing the time requires fresh recipient consent. Notices contain a generic shared-update message and do not grant access to the snapshot. Revoking or expiring a share removes its schedule and records consent revocations. No notice is sent externally.

## Wellness

The Wellness summary screen records optional self-reported energy, mood and sleep categories for the current UTC day. Check-ins are encrypted, can be updated with renewed consent, and can be deleted. Recent history is paginated. The summary also shows reminder counts. These categories have no clinical interpretation. Profile deletion removes check-ins and records revocations.

## Limits

All features use the local synthetic profile server. Notification schedules and receipts expose identifiers and UTC times or days in the database. Check-in values and owner notice preferences are encrypted. No real patient data is authorized. A production notification system needs independent privacy review and device testing.

Android background delivery requires an approved design and permission handling. [WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started) schedules work subject to system constraints. [Android notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission) requires user control on Android 13 and later. Exact delivery, device reboot, time zones and denied permissions remain unverified.
