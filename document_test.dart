import 'package:aegis_app/models/document.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses document detail with entities and timeline', () {
    final doc = DocumentDetail.fromJson({
      'id': 1,
      'title': 'notes',
      'filename': 'notes.txt',
      'size_bytes': 120,
      'created_at': '2026-12-04T10:00:00Z',
      'content': 'hello',
      'entities': {
        'emails': ['a@example.org'],
        'urls': <String>[],
        'ip_addresses': ['10.0.0.5'],
      },
      'timeline': [
        {'date': '2026-01-15', 'snippet': 'Seen on 2026-01-15'},
      ],
      'disclaimer': 'Check against the source.',
    });

    expect(doc.title, 'notes');
    expect(doc.emails.single, 'a@example.org');
    expect(doc.urls, isEmpty);
    expect(doc.ipAddresses.single, '10.0.0.5');
    expect(doc.timeline.single.date, '2026-01-15');
    expect(doc.createdAt.isUtc, isTrue);
  });
}
