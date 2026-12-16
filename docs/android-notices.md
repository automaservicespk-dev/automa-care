# Android local notices

The reminder screen can request one generic Android notification for the next occurrence of a synthetic reminder's UTC time. The user confirms each request and Android controls notification permission. The alarm is inexact and may be delayed. It does not transmit messages or include health information on the lock screen.

The native receiver checks a local opaque identifier before displaying the notice. Cancel, marking a reminder, deleting it, signing out or revoking a profile through the app removes the relevant alarm and displayed notice. Sign-out and profile revocation proceed even if device cancellation cannot be confirmed. A server-side change made outside the app cannot immediately revoke an already scheduled device alarm. Reboot, force-stop, system restrictions and permission changes can prevent delivery. No boot rescheduling or Care Circle external delivery is enabled.

## Physical verification

1. Use an approved debug APK and synthetic account on an Android device. Connect to the local development API using the documented debug setup.
2. Create a synthetic reminder a few minutes ahead in UTC. Choose Schedule one Android notice and accept the system permission prompt.
3. Put the app in the background. Check the generic notice after the scheduled time and allow for Android delays.
4. Repeat with permission denied, cancellation, deletion, sign-out and profile revocation. Confirm no notice appears after cancellation. Check lock-screen text contains no health details.
5. Repeat with the app closed from recents and document device model, Android version, battery settings and observed delay. Force-stop and reboot have separate platform restrictions.

The Kotlin bridge compiled offline using the cached Gradle toolchain with Flutter compilation excluded. Device delivery and Flutter widget execution remain unverified. [Android alarm guidance](https://developer.android.com/develop/background-work/services/alarms) and [permission guidance](https://developer.android.com/develop/ui/views/notifications/notification-permission) describe platform constraints.
