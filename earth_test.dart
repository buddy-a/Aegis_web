import 'package:aegis_app/models/earth.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses an earth event with nullable distance and magnitude', () {
    final e = EarthEvent.fromJson({
      'id': 2,
      'title': 'M4.2 earthquake, near Dar es Salaam',
      'summary': 'Magnitude 4.2, depth 10.0 km.',
      'source_name': 'USGS',
      'source_url': 'https://example.test/eq/1',
      'latitude': -6.8,
      'longitude': 39.3,
      'magnitude': 4,
      'occurred_at': '2026-12-07T01:00:00Z',
      'is_demo': false,
      'distance_km': null,
    });
    expect(e.magnitude, 4.0);
    expect(e.distanceKm, isNull);
    expect(e.isDemo, isFalse);
    expect(e.occurredAt.isUtc, isTrue);
  });

  test('parses an empty area analysis', () {
    final a = AreaAnalysis.fromJson({
      'event_count': 0,
      'max_magnitude': null,
      'nearest_title': null,
      'nearest_distance_km': null,
      'disclaimer': 'Not a risk level.',
    });
    expect(a.eventCount, 0);
    expect(a.maxMagnitude, isNull);
  });
}
