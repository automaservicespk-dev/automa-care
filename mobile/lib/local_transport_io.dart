import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'local_transport_result.dart';
export 'local_transport_result.dart';

Future<LocalResponse> localRequest(
  int port, String method, String path, {
  String? token,
  Map<String, dynamic>? body,
  Uint8List? png,
  Map<String, String>? query,
  bool preview = false,
}) async {
  final client = HttpClient()
    ..connectionTimeout = const Duration(seconds: 5)
    ..findProxy = (_) => 'DIRECT';
  try {
    final request = await client.openUrl(method, Uri.http('127.0.0.1:$port', path, query))
        .timeout(const Duration(seconds: 10));
    request.followRedirects = false;
    if (preview) request.headers.set('X-Care-Preview', 'synthetic-only');
    if (token != null) request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
    if (png != null) {
      request.headers.contentType = ContentType('image', 'png');
      request.headers.set('X-Synthetic-Only', 'true');
      request.headers.set('X-Consent-Version', 'synthetic-ocr-v1');
      request.add(png);
    }
    if (body != null) {
      request.headers.contentType = ContentType.json;
      request.write(jsonEncode(body));
    }
    final response = await request.close().timeout(const Duration(seconds: 20));
    final text = await utf8.decoder.bind(response).join().timeout(const Duration(seconds: 10));
    return LocalResponse(response.statusCode, text);
  } finally {
    client.close(force: true);
  }
}
