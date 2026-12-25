class NewsItem {
  const NewsItem({
    required this.source,
    required this.title,
    required this.link,
    required this.summary,
    required this.publishedAt,
  });

  final String source;
  final String title;
  final String link;
  final String summary;
  final DateTime publishedAt;

  factory NewsItem.fromJson(Map<String, dynamic> json) {
    return NewsItem(
      source: json['source'] as String,
      title: json['title'] as String,
      link: json['link'] as String,
      summary: json['summary'] as String,
      publishedAt: DateTime.parse(json['published_at'] as String).toLocal(),
    );
  }
}

class NotificationItem {
  const NotificationItem({required this.kind, required this.title, required this.at});

  final String kind;
  final String title;
  final DateTime at;

  factory NotificationItem.fromJson(Map<String, dynamic> json) {
    return NotificationItem(
      kind: json['kind'] as String,
      title: json['title'] as String,
      at: DateTime.parse(json['at'] as String).toLocal(),
    );
  }
}

class NotificationSummary {
  const NotificationSummary({
    required this.highAlerts,
    required this.majorQuakes,
    required this.news,
    required this.latest,
  });

  final int highAlerts;
  final int majorQuakes;
  final int news;
  final List<NotificationItem> latest;

  int get total => highAlerts + majorQuakes + news;

  factory NotificationSummary.fromJson(Map<String, dynamic> json) {
    return NotificationSummary(
      highAlerts: json['high_alerts'] as int,
      majorQuakes: json['major_quakes'] as int,
      news: json['news'] as int,
      latest: (json['latest'] as List<dynamic>)
          .map((e) => NotificationItem.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}
