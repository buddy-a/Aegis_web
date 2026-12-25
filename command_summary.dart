/// Models for GET /api/command/summary. Field names follow the backend JSON.

class EventItem {
  const EventItem({
    required this.id,
    required this.title,
    required this.category,
    required this.sourceName,
    required this.isDemo,
    required this.occurredAt,
  });

  final int id;
  final String title;
  final String category;
  final String sourceName;
  final bool isDemo;
  final DateTime occurredAt;

  factory EventItem.fromJson(Map<String, dynamic> json) {
    return EventItem(
      id: json['id'] as int,
      title: json['title'] as String,
      category: json['category'] as String,
      sourceName: json['source_name'] as String,
      isDemo: json['is_demo'] as bool,
      occurredAt: DateTime.parse(json['occurred_at'] as String),
    );
  }
}

class CategoryCount {
  const CategoryCount({required this.category, required this.count});

  final String category;
  final int count;

  factory CategoryCount.fromJson(Map<String, dynamic> json) {
    return CategoryCount(
      category: json['category'] as String,
      count: json['count'] as int,
    );
  }
}

class CommandSummary {
  const CommandSummary({
    required this.totalEvents,
    required this.demoEvents,
    required this.byCategory,
    required this.latest,
  });

  final int totalEvents;
  final int demoEvents;
  final List<CategoryCount> byCategory;
  final List<EventItem> latest;

  factory CommandSummary.fromJson(Map<String, dynamic> json) {
    final categories = json['by_category'] as List<dynamic>;
    final latest = json['latest'] as List<dynamic>;
    return CommandSummary(
      totalEvents: json['total_events'] as int,
      demoEvents: json['demo_events'] as int,
      byCategory: categories
          .map((e) => CategoryCount.fromJson(e as Map<String, dynamic>))
          .toList(),
      latest: latest
          .map((e) => EventItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
