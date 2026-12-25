/// Models for GET /api/graph. Every edge carries its evidence.

class GraphNode {
  const GraphNode({
    required this.id,
    required this.label,
    required this.type,
    required this.isDemo,
  });

  final String id;
  final String label;
  final String type;
  final bool isDemo;

  factory GraphNode.fromJson(Map<String, dynamic> json) {
    return GraphNode(
      id: json['id'] as String,
      label: json['label'] as String,
      type: json['type'] as String,
      isDemo: json['is_demo'] as bool,
    );
  }
}

class GraphEvidence {
  const GraphEvidence({required this.kind, required this.ref, required this.excerpt});

  final String kind;
  final String ref;
  final String excerpt;

  factory GraphEvidence.fromJson(Map<String, dynamic> json) {
    return GraphEvidence(
      kind: json['kind'] as String,
      ref: json['ref'] as String,
      excerpt: json['excerpt'] as String,
    );
  }
}

class GraphEdge {
  const GraphEdge({
    required this.id,
    required this.source,
    required this.target,
    required this.relation,
    required this.evidence,
  });

  final String id;
  final String source;
  final String target;
  final String relation;
  final List<GraphEvidence> evidence;

  factory GraphEdge.fromJson(Map<String, dynamic> json) {
    return GraphEdge(
      id: json['id'] as String,
      source: json['source'] as String,
      target: json['target'] as String,
      relation: json['relation'] as String,
      evidence: (json['evidence'] as List<dynamic>)
          .map((e) => GraphEvidence.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class GraphData {
  const GraphData({
    required this.nodes,
    required this.edges,
    required this.counts,
    required this.disclaimer,
  });

  final List<GraphNode> nodes;
  final List<GraphEdge> edges;
  final Map<String, int> counts;
  final String disclaimer;

  factory GraphData.fromJson(Map<String, dynamic> json) {
    final rawCounts = json['counts'] as Map<String, dynamic>;
    return GraphData(
      nodes: (json['nodes'] as List<dynamic>)
          .map((e) => GraphNode.fromJson(e as Map<String, dynamic>))
          .toList(),
      edges: (json['edges'] as List<dynamic>)
          .map((e) => GraphEdge.fromJson(e as Map<String, dynamic>))
          .toList(),
      counts: {for (final e in rawCounts.entries) e.key: e.value as int},
      disclaimer: json['disclaimer'] as String,
    );
  }
}
