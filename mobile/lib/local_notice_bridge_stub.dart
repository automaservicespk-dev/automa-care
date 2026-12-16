/// Non-Flutter command-line clients have no Android notification surface.
class LocalNoticeBridge {
  static Future<void> cancel(String id) async {}
  static Future<void> clear() async {}
  static Future<void> clearBestEffort() async {}
}
