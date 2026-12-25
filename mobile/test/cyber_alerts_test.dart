import 'package:aegis_app/models/cyber_alerts.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses alerts response with counts and nullable fields', () {
    final data = CyberAlerts.fromJson({
      'total_logs': 9,
      'demo_logs': 9,
      'counts': {'high': 1, 'medium': 3, 'low': 1},
      'disclaimer': 'Defensive review.',
      'alerts': [
        {
          'rule': 'off_hours_login',
          'severity': 'low',
          'title': 'Off-hours login for demo_user',
          'description': 'desc',
          'recommendation': 'rec',
          'username': 'demo_user',
          'ip_address': null,
          'count': 1,
          'first_seen': '2026-12-04T02:00:00Z',
          'last_seen': '2026-12-04T02:00:00Z',
        },
      ],
    });

    expect(data.totalLogs, 9);
    expect(data.counts['high'], 1);
    expect(data.alerts.single.rule, 'off_hours_login');
    expect(data.alerts.single.ipAddress, isNull);
    expect(data.alerts.single.lastSeen.isUtc, isTrue);
  });
}
