import 'dart:io';

import 'package:flutter/services.dart';

/// Android-only generic, one-time notices. No patient text crosses the channel.
class LocalNoticeBridge {
  static const _channel = MethodChannel('automa_care/local_notices');

  static Future<bool> schedule(String id, DateTime at) async {
    if (!Platform.isAndroid) return false;
    final allowed = await _channel.invokeMethod<bool>('permission') ?? false;
    if (!allowed) return false;
    return await _channel.invokeMethod<bool>('schedule', {
          'id': id,
          'at': at.millisecondsSinceEpoch,
        }) ??
        false;
  }

  static Future<void> cancel(String id) async {
    if (Platform.isAndroid) {
      await _channel.invokeMethod<bool>('cancel', {'id': id});
    }
  }

  static Future<void> clear() async {
    if (Platform.isAndroid) await _channel.invokeMethod<bool>('clear');
  }

  // Account revocation and sign-out must proceed even if Android is unavailable.
  static Future<void> clearBestEffort() async {
    try {
      await clear();
    } catch (_) {
      /* Device cancellation could not be confirmed. */
    }
  }

  static DateTime nextUtcTime(String time, DateTime now) {
    final parts = time.split(':').map(int.parse).toList();
    if (parts.length != 2 ||
        parts[0] > 23 ||
        parts[1] > 59 ||
        parts.any((p) => p < 0)) {
      throw const FormatException('Invalid UTC time');
    }
    final utc = now.toUtc();
    final today = DateTime.utc(
      utc.year,
      utc.month,
      utc.day,
      parts[0],
      parts[1],
    );
    return today.isAfter(utc) ? today : today.add(const Duration(days: 1));
  }
}
