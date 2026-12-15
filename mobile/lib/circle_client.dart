class CircleShare {
  const CircleShare(this.id, this.status, this.handle, this.expires);
  final String id;
  final String status;
  final String handle;
  final int expires;
  factory CircleShare.fromJson(Map<String, dynamic> json) => CircleShare(
    json['id'] as String,
    json['status'] as String,
    (json['owner_handle'] ?? json['recipient_handle']) as String,
    json['expires'] as int,
  );
}

class CircleInvitation {
  const CircleInvitation(this.id, this.code);
  final String id;
  final String code;
}

abstract interface class CircleClient {
  Future<List<CircleShare>> owned(String profile);
  Future<CircleInvitation> invite(String profile, String handle);
  Future<void> revokeShare(String profile, String share);
  Future<List<CircleShare>> inbox();
  Future<void> accept(String share, String code);
  Future<Map<String, String>> summary(String share, String code);
  Future<void> closeShare(String share);
  Future<List<String>> notifications();
}
