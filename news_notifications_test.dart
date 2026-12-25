import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_app/models/news_notifications.dart';

void main() {
  test('NotificationSummary totals and parses latest items', () {
    final s = NotificationSummary.fromJson({
      'high_alerts': 1,
      'major_quakes': 2,
      'news': 3,
      'latest': [
        {'kind': 'quake', 'title': 'M6.5 near somewhere', 'at': '2026-12-07T06:00:00Z'},
      ],
    });
    expect(s.total, 6);
    expect(s.latest.single.kind, 'quake');
  });

  test('NewsItem parses a headline', () {
    final n = NewsItem.fromJson({
      'source': 'CISA advisories',
      'title': 'Patch now',
      'link': 'https://example.org/a',
      'summary': 'Update today',
      'published_at': '2026-12-07T06:00:00Z',
    });
    expect(n.source, 'CISA advisories');
    expect(n.title, 'Patch now');
  });
}
