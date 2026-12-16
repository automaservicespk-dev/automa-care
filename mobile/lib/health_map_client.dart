class HealthMapEntry {
  const HealthMapEntry(
    this.id,
    this.kind,
    this.label,
    this.day,
    this.timeUtc,
    this.status,
  );
  final String id;
  final String kind;
  final String label;
  final String day;
  final String timeUtc;
  final String status;

  factory HealthMapEntry.fromJson(Map<String, dynamic> json) => HealthMapEntry(
    json['id'] as String,
    json['kind'] as String,
    json['label'] as String,
    json['day'] as String,
    json['time_utc'] as String,
    json['status'] as String,
  );
}

abstract interface class HealthMapClient {
  Future<List<HealthMapEntry>> healthMap(String profile);
  Future<void> createAppointment(
    String profile,
    String label,
    String day,
    String timeUtc,
  );
  Future<void> cancelAppointment(String profile, String id);
  Future<void> deleteAppointment(String profile, String id);
}

abstract interface class FacilityClient {
  Future<List<Map<String, dynamic>>> searchPublicFacilities(String city);
}
