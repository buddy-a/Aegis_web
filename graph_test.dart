import 'package:aegis_app/models/graph.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses graph edges with their evidence', () {
    final g = GraphData.fromJson({
      'nodes': [
        {'id': 'document:1', 'label': 'notes', 'type': 'document', 'is_demo': false},
        {'id': 'entity:email:a@x.org', 'label': 'a@x.org', 'type': 'entity', 'is_demo': false},
      ],
      'edges': [
        {
          'id': 'document:1|mentions|entity:email:a@x.org',
          'source': 'document:1',
          'target': 'entity:email:a@x.org',
          'relation': 'mentions',
          'evidence': [
            {'kind': 'document', 'ref': 'document:1', 'excerpt': 'a@x.org'},
          ],
        },
      ],
      'counts': {'document': 1, 'entity': 1},
      'disclaimer': 'Check the source.',
    });

    expect(g.nodes.length, 2);
    expect(g.edges.single.evidence.single.ref, 'document:1');
    expect(g.counts['entity'], 1);
  });
}
