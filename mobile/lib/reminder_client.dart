class CareReminder {
  const CareReminder(this.id, this.label, this.timeUtc, this.status);
  final String id;
  final String label;
  final String timeUtc;
  final String status;

  factory CareReminder.fromJson(Map<String, dynamic> json) => CareReminder(
    json['id'] as String,
    json['label'] as String,
    json['time_utc'] as String,
    json['status'] as String,
  );
}

class ReminderDay {
  const ReminderDay(this.dayUtc, this.reminders, this.summary);
  final String dayUtc;
  final List<CareReminder> reminders;
  final Map<String, int> summary;

  factory ReminderDay.fromJson(Map<String, dynamic> json) => ReminderDay(
    json['day_utc'] as String,
    (json['reminders'] as List<dynamic>)
        .map((v) => CareReminder.fromJson(v as Map<String, dynamic>))
        .toList(),
    (json['summary'] as Map<String, dynamic>).map(
      (k, v) => MapEntry(k, v as int),
    ),
  );
}

abstract interface class ReminderClient {
  Future<ReminderDay> reminderDay(String profile);
  Future<void> createReminder(String profile, String label, String timeUtc);
  Future<void> markReminder(String profile, String id, String status);
  Future<void> deleteReminder(String profile, String id);
}
