/// Models for /api/documents. Field names follow the backend JSON.

class DocumentSummary {
  const DocumentSummary({
    required this.id,
    required this.title,
    required this.filename,
    required this.sizeBytes,
    required this.createdAt,
  });

  final int id;
  final String title;
  final String filename;
  final int sizeBytes;
  final DateTime createdAt;

  factory DocumentSummary.fromJson(Map<String, dynamic> json) {
    return DocumentSummary(
      id: json['id'] as int,
      title: json['title'] as String,
      filename: json['filename'] as String,
      sizeBytes: json['size_bytes'] as int,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class TimelineEntry {
  const TimelineEntry({required this.date, required this.snippet});

  final String date;
  final String snippet;

  factory TimelineEntry.fromJson(Map<String, dynamic> json) {
    return TimelineEntry(
      date: json['date'] as String,
      snippet: json['snippet'] as String,
    );
  }
}

class DocumentDetail extends DocumentSummary {
  const DocumentDetail({
    required super.id,
    required super.title,
    required super.filename,
    required super.sizeBytes,
    required super.createdAt,
    required this.content,
    required this.emails,
    required this.urls,
    required this.ipAddresses,
    required this.timeline,
    required this.disclaimer,
  });

  final String content;
  final List<String> emails;
  final List<String> urls;
  final List<String> ipAddresses;
  final List<TimelineEntry> timeline;
  final String disclaimer;

  factory DocumentDetail.fromJson(Map<String, dynamic> json) {
    final entities = json['entities'] as Map<String, dynamic>;
    List<String> strings(String key) =>
        (entities[key] as List<dynamic>).cast<String>();

    return DocumentDetail(
      id: json['id'] as int,
      title: json['title'] as String,
      filename: json['filename'] as String,
      sizeBytes: json['size_bytes'] as int,
      createdAt: DateTime.parse(json['created_at'] as String),
      content: json['content'] as String,
      emails: strings('emails'),
      urls: strings('urls'),
      ipAddresses: strings('ip_addresses'),
      timeline: (json['timeline'] as List<dynamic>)
          .map((e) => TimelineEntry.fromJson(e as Map<String, dynamic>))
          .toList(),
      disclaimer: json['disclaimer'] as String,
    );
  }
}
