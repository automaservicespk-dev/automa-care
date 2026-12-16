abstract interface class HealthContextClient {
  Future<Map<String, dynamic>?> healthContext(String profile);
  Future<void> createHealthContext(String profile, Map<String, dynamic> fields);
  Future<void> deleteHealthContext(String profile, String id);
}
