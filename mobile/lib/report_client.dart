import 'dart:typed_data';

class ReportScan {
  const ReportScan(this.text, this.explanations, this.notice);
  final String text;
  final List<String> explanations;
  final String notice;
  factory ReportScan.fromJson(Map<String, dynamic> json) => ReportScan(
    json['text'] as String,
    (json['explanations'] as List<dynamic>).cast<String>(),
    json['notice'] as String,
  );
}

abstract interface class ReportClient {
  Future<ReportScan> scan(String profile, Uint8List png);
}
