import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'assistant_client.dart';
import 'circle_client.dart';
import 'health_context_client.dart';
import 'health_map_client.dart';
import 'local_notice_bridge_stub.dart'
    if (dart.library.ui) 'local_notice_bridge.dart';
import 'notification_client.dart';
import 'plan_client.dart';
import 'report_client.dart';
import 'reminder_client.dart';
import 'wellness_client.dart';

class CareProfile {
  const CareProfile(this.id, this.label, this.ageBand);
  final String id;
  final String label;
  final String ageBand;

  factory CareProfile.fromJson(Map<String, dynamic> json) => CareProfile(
    json['id'] as String,
    json['label'] as String,
    json['age_band'] as String,
  );
}

class ProfileRequestException implements Exception {
  const ProfileRequestException(this.status);
  final int status;
}

abstract interface class ProfileClient {
  Future<void> register(String handle, String password);
  Future<void> login(String handle, String password);
  Future<List<CareProfile>> list();
  Future<void> save(String label, String ageBand, {String? id});
  Future<void> revoke(String id);
  Future<void> logout();
  void forget();
}

/// Debug transport to the local server through adb reverse. No token is persisted.
class LoopbackProfileClient
    implements
        ProfileClient,
        AssistantClient,
        ReportAwareAssistantClient,
        ReportClient,
        ReportHistoryClient,
        HealthContextClient,
        CircleClient,
        ReminderClient,
        NotificationClient,
        WellnessClient,
        HealthMapClient,
        FacilityClient,
        PlanClient {
  LoopbackProfileClient({this.port = 8000}) {
    if (port < 1024 || port > 65535) throw ArgumentError.value(port, 'port');
  }
  final int port;
  String? _token;

  Future<Map<String, dynamic>> _request(
    String method,
    String path, {
    Map<String, dynamic>? body,
    Uint8List? png,
    Map<String, String>? query,
  }) async {
    final client = HttpClient()
      ..connectionTimeout = const Duration(seconds: 5)
      ..findProxy = (_) => 'DIRECT';
    try {
      final request = await client
          .openUrl(method, Uri.http('127.0.0.1:$port', path, query))
          .timeout(const Duration(seconds: 10));
      request.followRedirects = false;
      if (_token != null) {
        request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $_token');
      }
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
      final response = await request.close().timeout(
        const Duration(seconds: 20),
      );
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw ProfileRequestException(response.statusCode);
      }
      if (response.statusCode == 204) return {};
      final text = await utf8.decoder
          .bind(response)
          .join()
          .timeout(const Duration(seconds: 10));
      return jsonDecode(text) as Map<String, dynamic>;
    } finally {
      client.close(force: true);
    }
  }

  @override
  Future<void> register(String handle, String password) async {
    await _request(
      'POST',
      '/local/accounts',
      body: {'handle': handle, 'password': password},
    );
  }

  @override
  Future<void> login(String handle, String password) async {
    _token = null;
    await LocalNoticeBridge.clearBestEffort();
    final result = await _request(
      'POST',
      '/local/sessions',
      body: {'handle': handle, 'password': password},
    );
    _token = result['token'] as String;
  }

  @override
  Future<List<CareProfile>> list() async {
    final result = await _request('GET', '/local/profiles');
    return (result['profiles'] as List<dynamic>)
        .map((item) => CareProfile.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> save(String label, String ageBand, {String? id}) async {
    final body = <String, dynamic>{
      'label': label,
      'age_band': ageBand,
      'synthetic_only': true,
    };
    if (id == null) {
      body.addAll({'consent': true, 'consent_version': 'synthetic-profile-v1'});
    }
    await _request(
      id == null ? 'POST' : 'PUT',
      id == null
          ? '/local/profiles'
          : '/local/profiles/${Uri.encodeComponent(id)}',
      body: body,
    );
  }

  @override
  Future<void> revoke(String id) async {
    await LocalNoticeBridge.clearBestEffort();
    await _request('DELETE', '/local/profiles/${Uri.encodeComponent(id)}');
  }

  @override
  Future<void> logout() async {
    await LocalNoticeBridge.clearBestEffort();
    try {
      if (_token != null) await _request('DELETE', '/local/sessions/current');
    } finally {
      _token = null;
    }
  }

  String _maPath(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}/ma';

  @override
  Future<List<MaThread>> threads(String profile) async {
    final result = await _request('GET', '${_maPath(profile)}/threads');
    return (result['threads'] as List<dynamic>)
        .map((v) => MaThread.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> createThread(String profile, String title, String topic) async {
    await _request(
      'POST',
      '${_maPath(profile)}/threads',
      body: {
        'title': title,
        'topic': topic,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-thread-v1',
      },
    );
  }

  @override
  Future<List<MaMessage>> messages(String profile, String thread) async {
    final result = await _request(
      'GET',
      '${_maPath(profile)}/threads/${Uri.encodeComponent(thread)}/messages',
    );
    return (result['messages'] as List<dynamic>)
        .map((v) => MaMessage.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> send(String profile, String thread, String text) async {
    final result = await _request(
      'POST',
      '${_maPath(profile)}/threads/${Uri.encodeComponent(thread)}/messages',
      body: {'text': text, 'synthetic_only': true},
    );
    final messages = result['messages'] as List<dynamic>;
    if (messages.any(
      (m) => (m as Map<String, dynamic>)['persisted'] == false,
    )) {
      throw const EmergencyNoticeException();
    }
  }

  @override
  Future<void> sendWithReviewedReports(
    String profile,
    String thread,
    String text,
  ) async {
    final result = await _request(
      'POST',
      '${_maPath(profile)}/threads/${Uri.encodeComponent(thread)}/messages',
      body: {
        'text': text,
        'synthetic_only': true,
        'use_reviewed_reports': true,
      },
    );
    final messages = result['messages'] as List<dynamic>;
    if (messages.any(
      (m) => (m as Map<String, dynamic>)['persisted'] == false,
    )) {
      throw const EmergencyNoticeException();
    }
  }

  @override
  Future<void> deleteThread(String profile, String thread) async {
    await _request(
      'DELETE',
      '${_maPath(profile)}/threads/${Uri.encodeComponent(thread)}',
    );
  }

  @override
  Future<List<MaMemory>> memories(String profile) async {
    final result = await _request('GET', '${_maPath(profile)}/memories');
    return (result['memories'] as List<dynamic>)
        .map((v) => MaMemory.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<List<MaMemory>> context(String profile, String thread) async {
    final result = await _request(
      'GET',
      '${_maPath(profile)}/threads/${Uri.encodeComponent(thread)}/context',
    );
    return (result['memories'] as List<dynamic>)
        .map((v) => MaMemory.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> addMemory(String profile, String topic, String text) async {
    await _request(
      'POST',
      '${_maPath(profile)}/memories',
      body: {
        'topic': topic,
        'text': text,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-memory-v1',
      },
    );
  }

  @override
  Future<void> deleteMemory(String profile, String id) async {
    await _request(
      'DELETE',
      '${_maPath(profile)}/memories/${Uri.encodeComponent(id)}',
    );
  }

  @override
  Future<Map<String, dynamic>?> healthContext(String profile) async {
    final result = await _request('GET', '${_maPath(profile)}/health-context');
    return result['health_context'] as Map<String, dynamic>?;
  }

  @override
  Future<void> createHealthContext(
    String profile,
    Map<String, dynamic> fields,
  ) async {
    await _request(
      'POST',
      '${_maPath(profile)}/health-context',
      body: {
        ...fields,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-health-context-v1',
      },
    );
  }

  @override
  Future<void> deleteHealthContext(String profile, String id) =>
      deleteMemory(profile, id);

  String _reports(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}/reports';

  @override
  Future<void> saveReport(
    String profile,
    String ticket,
    Map<String, String> fields,
  ) async {
    await _request(
      'POST',
      _reports(profile),
      body: {
        'ticket': ticket,
        'fields': fields,
        'verified': true,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-report-history-v1',
      },
    );
  }

  @override
  Future<List<Map<String, dynamic>>> reportHistory(String profile) async {
    final result = await _request('GET', _reports(profile));
    return (result['reports'] as List<dynamic>).cast<Map<String, dynamic>>();
  }

  @override
  Future<void> deleteReport(String profile, String id) async {
    await _request('DELETE', '${_reports(profile)}/${Uri.encodeComponent(id)}');
  }

  @override
  Future<ReportScan> scan(String profile, Uint8List png) async {
    final result = await _request(
      'POST',
      '/local/profiles/${Uri.encodeComponent(profile)}/reports/scan',
      png: png,
    );
    return ReportScan.fromJson(result);
  }

  String _circleProfile(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}/circle';
  String _circleShare(String share) =>
      '/local/circle/shares/${Uri.encodeComponent(share)}';

  @override
  Future<List<CircleShare>> owned(String profile) async {
    final result = await _request('GET', _circleProfile(profile));
    return (result['shares'] as List<dynamic>)
        .map((v) => CircleShare.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<CircleInvitation> invite(String profile, String handle) async {
    final result = await _request(
      'POST',
      _circleProfile(profile),
      body: {
        'recipient_handle': handle,
        'consent': true,
        'consent_version': 'synthetic-circle-v1',
      },
    );
    return CircleInvitation(
      result['id'] as String,
      result['share_code'] as String,
    );
  }

  @override
  Future<void> revokeShare(String profile, String share) async {
    await _request(
      'DELETE',
      '${_circleProfile(profile)}/${Uri.encodeComponent(share)}',
    );
  }

  @override
  Future<List<CircleShare>> inbox() async {
    final result = await _request('GET', '/local/circle/inbox');
    return (result['shares'] as List<dynamic>)
        .map((v) => CircleShare.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> accept(String share, String code) async {
    await _request(
      'POST',
      '${_circleShare(share)}/accept',
      body: {
        'code': code,
        'consent': true,
        'consent_version': 'synthetic-circle-v1',
      },
    );
  }

  @override
  Future<Map<String, String>> summary(String share, String code) async {
    final result = await _request(
      'POST',
      '${_circleShare(share)}/summary',
      body: {'code': code},
    );
    return {
      'label': result['label'] as String,
      'age_band': result['age_band'] as String,
    };
  }

  @override
  Future<void> closeShare(String share) async {
    await _request('DELETE', _circleShare(share));
  }

  @override
  Future<List<String>> notifications() async {
    final result = await _request('GET', '/local/circle/notifications');
    return (result['events'] as List<dynamic>)
        .map((v) => (v as Map<String, dynamic>)['kind'] as String)
        .toList();
  }

  String _wellness(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}/wellness';

  @override
  Future<Map<String, dynamic>> wellnessToday(String profile) =>
      _request('GET', '${_wellness(profile)}/today');

  @override
  Future<List<Map<String, dynamic>>> wellnessHistory(
    String profile, {
    String? before,
  }) async {
    final result = await _request(
      'GET',
      _wellness(profile),
      query: before == null ? null : {'before': before},
    );
    return (result['checkins'] as List<dynamic>).cast<Map<String, dynamic>>();
  }

  @override
  Future<void> saveWellness(
    String profile,
    String energy,
    String mood,
    String sleep,
  ) async {
    await _request(
      'PUT',
      '${_wellness(profile)}/today',
      body: {
        'energy': energy,
        'mood': mood,
        'sleep': sleep,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-wellness-v1',
      },
    );
  }

  @override
  Future<void> deleteWellness(String profile, String day) async {
    await _request(
      'DELETE',
      '${_wellness(profile)}/${Uri.encodeComponent(day)}',
    );
  }

  String _noticePath(String? profile, String? share) {
    if (share == null) {
      return '/local/profiles/${Uri.encodeComponent(profile!)}/notifications';
    }
    if (profile == null) {
      return '/local/circle/shares/${Uri.encodeComponent(share)}/notifications';
    }
    return '/local/profiles/${Uri.encodeComponent(profile)}/circle/${Uri.encodeComponent(share)}/notifications';
  }

  @override
  Future<Map<String, dynamic>?> notificationSettings(
    String? profile,
    String? share,
  ) async {
    final path = _noticePath(profile, share);
    final result = await _request(
      'GET',
      share == null ? '$path/settings' : path,
    );
    return result['settings'] as Map<String, dynamic>?;
  }

  @override
  Future<void> enableNotifications(
    String? profile,
    String? share,
    String time,
  ) async {
    final path = _noticePath(profile, share);
    if (share == null) {
      await _request(
        'PUT',
        '$path/settings',
        body: {
          'summary_time_utc': time,
          'consent': true,
          'consent_version': 'synthetic-notifications-v1',
        },
      );
    } else {
      await _request(
        'PUT',
        path,
        body: {
          if (profile != null) 'time_utc': time,
          'consent': true,
          'consent_version': 'synthetic-circle-notifications-v1',
        },
      );
    }
  }

  @override
  Future<void> disableNotifications(String? profile, String? share) async {
    final path = _noticePath(profile, share);
    await _request('DELETE', share == null ? '$path/settings' : path);
  }

  @override
  Future<List<Map<String, dynamic>>> notificationEvents(String? profile) async {
    final path = profile == null
        ? '/local/circle/scheduled-notifications'
        : _noticePath(profile, null);
    final result = await _request('GET', path);
    return (result['events'] as List<dynamic>).cast<Map<String, dynamic>>();
  }

  @override
  Future<void> acknowledgeNotification(String? profile, String id) async {
    final path = profile == null
        ? '/local/circle/scheduled-notifications/ack'
        : '${_noticePath(profile, null)}/ack';
    await _request('POST', path, body: {'id': id});
  }

  String _reminders(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}/reminders';

  @override
  Future<ReminderDay> reminderDay(String profile) async =>
      ReminderDay.fromJson(await _request('GET', _reminders(profile)));

  @override
  Future<void> createReminder(
    String profile,
    String label,
    String timeUtc,
  ) async {
    await _request(
      'POST',
      _reminders(profile),
      body: {
        'label': label,
        'time_utc': timeUtc,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-reminder-v1',
      },
    );
  }

  @override
  Future<void> markReminder(String profile, String id, String status) async {
    await LocalNoticeBridge.cancel(id).catchError((Object _) {});
    await _request(
      'PUT',
      '${_reminders(profile)}/${Uri.encodeComponent(id)}/today',
      body: {'status': status},
    );
  }

  @override
  Future<void> deleteReminder(String profile, String id) async {
    await LocalNoticeBridge.cancel(id).catchError((Object _) {});
    await _request(
      'DELETE',
      '${_reminders(profile)}/${Uri.encodeComponent(id)}',
    );
  }

  @override
  Future<List<Map<String, dynamic>>> searchPublicFacilities(String city) async {
    final result = await _request(
      'POST',
      '/local/public-facilities',
      body: {'city': city, 'location_consent': true},
    );
    return (result['facilities'] as List<dynamic>).cast<Map<String, dynamic>>();
  }

  String _mapBase(String profile) =>
      '/local/profiles/${Uri.encodeComponent(profile)}';

  @override
  Future<List<HealthMapEntry>> healthMap(String profile) async {
    final result = await _request('GET', '${_mapBase(profile)}/health-map');
    return (result['entries'] as List<dynamic>)
        .map((v) => HealthMapEntry.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<void> createAppointment(
    String profile,
    String label,
    String day,
    String timeUtc,
  ) async {
    await _request(
      'POST',
      '${_mapBase(profile)}/appointments',
      body: {
        'label': label,
        'day': day,
        'time_utc': timeUtc,
        'synthetic_only': true,
        'consent': true,
        'consent_version': 'synthetic-appointment-v1',
      },
    );
  }

  @override
  Future<void> cancelAppointment(String profile, String id) async {
    await _request(
      'POST',
      '${_mapBase(profile)}/appointments/${Uri.encodeComponent(id)}/cancel',
    );
  }

  @override
  Future<void> deleteAppointment(String profile, String id) async {
    await _request(
      'DELETE',
      '${_mapBase(profile)}/appointments/${Uri.encodeComponent(id)}',
    );
  }

  @override
  Future<PlanAccess> planAccess() async {
    final result = await _request('GET', '/local/entitlements');
    return PlanAccess(
      result['plan'] as String?,
      (result['features'] as List<dynamic>).cast<String>(),
    );
  }

  @override
  void forget() {
    _token = null;
    unawaited(LocalNoticeBridge.clear().catchError((Object _) {}));
  }
}
