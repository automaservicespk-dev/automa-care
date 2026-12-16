import 'dart:typed_data';

class ReportScan {
  const ReportScan(
    this.text,
    this.explanations,
    this.notice, {
    this.fields = const {},
    this.ticket,
  });
  final String text;
  final List<String> explanations;
  final String notice;
  final Map<String, String> fields;
  final String? ticket;
  factory ReportScan.fromJson(Map<String, dynamic> json) => ReportScan(
    json['text'] as String,
    (json['explanations'] as List<dynamic>).cast<String>(),
    json['notice'] as String,
    fields: (json['fields'] as Map<String, dynamic>).cast<String, String>(),
    ticket: json['review_ticket'] as String,
  );
}

abstract interface class ReportClient {
  Future<ReportScan> scan(String profile, Uint8List png);
}

abstract interface class ReportHistoryClient {
  Future<void> saveReport(
    String profile,
    String ticket,
    Map<String, String> fields,
  );
  Future<List<Map<String, dynamic>>> reportHistory(String profile);
  Future<void> deleteReport(String profile, String id);
}
