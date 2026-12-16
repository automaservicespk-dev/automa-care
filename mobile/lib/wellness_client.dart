abstract interface class WellnessClient {
  Future<Map<String, dynamic>> wellnessToday(String profile);
  Future<List<Map<String, dynamic>>> wellnessHistory(
    String profile, {
    String? before,
  });
  Future<void> saveWellness(
    String profile,
    String energy,
    String mood,
    String sleep,
  );
  Future<void> deleteWellness(String profile, String day);
}
