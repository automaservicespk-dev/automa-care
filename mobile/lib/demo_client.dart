import 'dart:convert';
import 'local_transport.dart';

enum DemoEvent {
  checkIn('check_in', 'Routine check-in'),
  appointmentNote('appointment_note', 'Appointment note'),
  documentReceived('document_received', 'Document received');

  const DemoEvent(this.wire, this.label);
  final String wire;
  final String label;

  static DemoEvent fromWire(String value) =>
      values.firstWhere((event) => event.wire == value);
}

class DemoEntry {
  const DemoEntry(this.id, this.kind, this.recordedAt);
  final String id;
  final DemoEvent kind;
  final DateTime recordedAt;
}

class DemoWorkspace {
  const DemoWorkspace(this.profile, this.events);
  final String profile;
  final List<DemoEntry> events;

  factory DemoWorkspace.fromJson(Map<String, dynamic> json) => DemoWorkspace(
    json['profile'] as String,
    (json['events'] as List<dynamic>)
        .map((item) {
          final entry = item as Map<String, dynamic>;
          return DemoEntry(
            entry['id'] as String,
            DemoEvent.fromWire(entry['kind'] as String),
            DateTime.parse(entry['recorded_at'] as String),
          );
        })
        .toList(growable: false),
  );
}

abstract interface class DemoClient {
  Future<DemoWorkspace> start();
  Future<DemoWorkspace> add(DemoEvent event);
  Future<void> close();
}

/// Debug-only loopback transport. Android uses adb reverse tcp:8000 tcp:8000.
/// Tokens are held only in memory and never sent to a redirected address.
class LoopbackDemoClient implements DemoClient {
  String? _token;

  Future<Map<String, dynamic>> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
  }) async {
    final response = await localRequest(8000, method, path, token: _token, body: body);
    if (response.status < 200 || response.status >= 300) {
      throw StateError('Local demo request failed');
    }
    if (response.status == 204) return {};
    return jsonDecode(response.body) as Map<String, dynamic>;
  }

  @override
  Future<DemoWorkspace> start() async {
    _token = null;
    final response = await _request(
      'POST',
      '/demo/sessions',
      body: {'synthetic_only': true},
    );
    final workspace = DemoWorkspace.fromJson(
      response['workspace'] as Map<String, dynamic>,
    );
    _token = response['token'] as String;
    return workspace;
  }

  @override
  Future<DemoWorkspace> add(DemoEvent event) async {
    if (_token == null) throw StateError('No active demo session');
    final response = await _request(
      'POST',
      '/demo/session/events',
      body: {'kind': event.wire},
    );
    return DemoWorkspace.fromJson(response);
  }

  @override
  Future<void> close() async {
    try {
      if (_token != null) await _request('DELETE', '/demo/session');
    } finally {
      _token = null;
    }
  }
}
