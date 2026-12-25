import 'package:aegis_app/models/command_summary.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses the summary JSON from the backend', () {
    final summary = CommandSummary.fromJson({
      'total_events': 2,
      'demo_events': 2,
      'by_category': [
        {'category': 'cyber', 'count': 2},
      ],
      'latest': [
        {
          'id': 7,
          'title': 'DEMO: Test row',
          'summary': 'x',
          'category': 'cyber',
          'source_name': 'DEMO SOURCE',
          'source_url': null,
          'latitude': null,
          'longitude': null,
          'occurred_at': '2026-11-20T08:30:00Z',
          'is_demo': true,
        },
      ],
    });

    expect(summary.totalEvents, 2);
    expect(summary.demoEvents, 2);
    expect(summary.byCategory.single.category, 'cyber');
    expect(summary.byCategory.single.count, 2);
    expect(summary.latest.single.id, 7);
    expect(summary.latest.single.isDemo, isTrue);
    expect(summary.latest.single.occurredAt.isUtc, isTrue);
  });

  test('handles an empty backend (empty state)', () {
    final summary = CommandSummary.fromJson({
      'total_events': 0,
      'demo_events': 0,
      'by_category': <dynamic>[],
      'latest': <dynamic>[],
    });

    expect(summary.totalEvents, 0);
    expect(summary.latest, isEmpty);
    expect(summary.byCategory, isEmpty);
  });
}
