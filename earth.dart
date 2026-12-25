/// Models for /api/earth. Field names follow the backend JSON.

class EarthEvent {
  const EarthEvent({
    required this.id,
    required this.title,
    required this.summary,
    required this.sourceName,
    required this.sourceUrl,
    required this.latitude,
    required this.longitude,
    required this.magnitude,
    required this.occurredAt,
    required this.isDemo,
    required this.distanceKm,
  });

  final int id;
  final String title;
  final String summary;
  final String sourceName;
  final String? sourceUrl;
  final double? latitude;
  final double? longitude;
  final double? magnitude;
  final DateTime occurredAt;
  final bool isDemo;
  final double? distanceKm;

  factory EarthEvent.fromJson(Map<String, dynamic> json) {
    return EarthEvent(
      id: json['id'] as int,
      title: json['title'] as String,
      summary: json['summary'] as String,
      sourceName: json['source_name'] as String,
      sourceUrl: json['source_url'] as String?,
      latitude: (json['latitude'] as num?)?.toDouble(),
      longitude: (json['longitude'] as num?)?.toDouble(),
      magnitude: (json['magnitude'] as num?)?.toDouble(),
      occurredAt: DateTime.parse(json['occurred_at'] as String),
      isDemo: json['is_demo'] as bool,
      distanceKm: (json['distance_km'] as num?)?.toDouble(),
    );
  }
}

class AreaAnalysis {
  const AreaAnalysis({
    required this.eventCount,
    required this.maxMagnitude,
    required this.nearestTitle,
    required this.nearestDistanceKm,
    required this.disclaimer,
  });

  final int eventCount;
  final double? maxMagnitude;
  final String? nearestTitle;
  final double? nearestDistanceKm;
  final String disclaimer;

  factory AreaAnalysis.fromJson(Map<String, dynamic> json) {
    return AreaAnalysis(
      eventCount: json['event_count'] as int,
      maxMagnitude: (json['max_magnitude'] as num?)?.toDouble(),
      nearestTitle: json['nearest_title'] as String?,
      nearestDistanceKm: (json['nearest_distance_km'] as num?)?.toDouble(),
      disclaimer: json['disclaimer'] as String,
    );
  }
}
