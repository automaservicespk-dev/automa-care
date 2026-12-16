abstract interface class NotificationClient {
  Future<Map<String, dynamic>?> notificationSettings(
    String? profile,
    String? share,
  );
  Future<void> enableNotifications(String? profile, String? share, String time);
  Future<void> disableNotifications(String? profile, String? share);
  Future<List<Map<String, dynamic>>> notificationEvents(String? profile);
  Future<void> acknowledgeNotification(String? profile, String id);
}
