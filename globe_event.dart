/// One event with a location, from GET /api/globe/events.
class GlobeEvent {
  const GlobeEvent({
    required this.id,
    required this.title,
    required this.summary,
    required this.category,
    required this.sourceName,
    required this.latitude,
    required this.longitude,
    required this.occurredAt,
    required this.isDemo,
  });

  final int id;
  final String title;
  final String summary;
  final String category;
  final String sourceName;
  final double latitude;
  final double longitude;
  final DateTime occurredAt;
  final bool isDemo;

  factory GlobeEvent.fromJson(Map<String, dynamic> json) {
    return GlobeEvent(
      id: json['id'] as int,
      title: json['title'] as String,
      summary: json['summary'] as String,
      category: json['category'] as String,
      sourceName: json['source_name'] as String,
      // JSON numbers may arrive as int (e.g. 0), so convert through num.
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      isDemo: json['is_demo'] as bool,
    );
  }
}
