import 'package:flutter_test/flutter_test.dart';
import 'package:automa_care/local_notice_bridge.dart';

void main() {
  test('next UTC time rolls over midnight', () {
    final now = DateTime.utc(2026, 12, 16, 23, 59);
    expect(
      LocalNoticeBridge.nextUtcTime('00:05', now),
      DateTime.utc(2026, 12, 17, 0, 5),
    );
    expect(
      LocalNoticeBridge.nextUtcTime('23:59', now),
      DateTime.utc(2026, 12, 17, 23, 59),
    );
  });
  test('rejects invalid times', () {
    for (final value in ['24:00', '00:60', '-1:00', 'bad']) {
      expect(
        () => LocalNoticeBridge.nextUtcTime(value, DateTime.now()),
        throwsFormatException,
      );
    }
  });
}
