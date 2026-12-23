const maTopics = ['wellness', 'visit_prep', 'medication_questions', 'general'];

class MaThread {
  const MaThread(this.id, this.title, this.topic);
  final String id;
  final String title;
  final String topic;
  factory MaThread.fromJson(Map<String, dynamic> json) => MaThread(
    json['id'] as String,
    json['title'] as String,
    json['topic'] as String,
  );
}

class MaReference {
  const MaReference(this.title, this.summary, this.url);
  final String title;
  final String summary;
  final String url;
  factory MaReference.fromJson(Map<String, dynamic> json) => MaReference(
    json['title'] as String,
    json['summary'] as String,
    json['url'] as String,
  );
}

class MaMessage {
  const MaMessage(this.role, this.text, {this.references = const [], this.provider});
  final String role;
  final String text;
  final String? provider;
  final List<MaReference> references;
  factory MaMessage.fromJson(Map<String, dynamic> json) => MaMessage(
    json['role'] as String,
    json['text'] as String,
    provider: json['provider'] as String?,
    references: (json['references'] as List<dynamic>? ?? [])
        .map((v) => MaReference.fromJson(v as Map<String, dynamic>))
        .toList(),
  );
}

class MaMemory {
  const MaMemory(this.id, this.topic, this.text);
  final String id;
  final String topic;
  final String text;
  factory MaMemory.fromJson(Map<String, dynamic> json) => MaMemory(
    json['id'] as String,
    json['topic'] as String,
    json['text'] as String,
  );
}

/// An emergency response was provided without saving because the thread is full.
class EmergencyNoticeException implements Exception {
  const EmergencyNoticeException();
}

abstract interface class AssistantClient {
  Future<List<MaThread>> threads(String profile);
  Future<void> createThread(String profile, String title, String topic);
  Future<List<MaMessage>> messages(String profile, String thread);
  Future<void> send(String profile, String thread, String text);
  Future<void> deleteThread(String profile, String thread);
  Future<List<MaMemory>> memories(String profile);
  Future<List<MaMemory>> context(String profile, String thread);
  Future<void> addMemory(String profile, String topic, String text);
  Future<void> deleteMemory(String profile, String id);
}

abstract interface class ReportAwareAssistantClient {
  Future<void> sendWithReviewedReports(
    String profile,
    String thread,
    String text,
  );
}
