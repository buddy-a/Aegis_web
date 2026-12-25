import 'package:aegis_app/models/globe_event.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a located event, including integer coordinates', () {
    final e = GlobeEvent.fromJson({
      'id': 3,
      'title': 'DEMO: Sample coastal weather alert',
      'summary': 'Fictional sample row.',
      'category': 'environment',
      'source_name': 'DEMO SOURCE',
      'source_url': null,
      'latitude': -6,
      'longitude': 39.3,
      'occurred_at': '2026-11-27T08:00:00Z',
      'is_demo': true,
    });

    expect(e.id, 3);
    expect(e.latitude, -6.0);
    expect(e.longitude, 39.3);
    expect(e.category, 'environment');
    expect(e.isDemo, isTrue);
    expect(e.occurredAt.isUtc, isTrue);
  });
}
