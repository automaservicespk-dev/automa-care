// The preview is served by the loopback API on the same origin.
// ignore: deprecated_member_use
import 'dart:html';
import 'dart:convert';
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
  if (Uri.base.scheme != 'http' || Uri.base.host != '127.0.0.1' ||
      Uri.base.port != port || !path.startsWith('/local/')) {
    throw StateError('The preview requires the local Care server');
  }
  final headers = <String, String>{};
  if (preview) headers['X-Care-Preview'] = 'synthetic-only';
  if (token != null) headers['Authorization'] = 'Bearer $token';
  if (body != null) headers['Content-Type'] = 'application/json';
  if (png != null) {
    headers['Content-Type'] = 'image/png';
    headers['X-Synthetic-Only'] = 'true';
    headers['X-Consent-Version'] = 'synthetic-ocr-v1';
  }
  final url = Uri(path: path, queryParameters: query).toString();
  final response = await HttpRequest.request(
    url, method: method, requestHeaders: headers,
    sendData: png ?? (body == null ? null : jsonEncode(body)),
  ).timeout(const Duration(seconds: 30));
  return LocalResponse(response.status ?? 0, response.responseText ?? '');
}
