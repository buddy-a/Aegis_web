/// Models for GET /api/cyber/alerts. Field names follow the backend JSON.

class CyberAlert {
  const CyberAlert({
    required this.rule,
    required this.severity,
    required this.title,
    required this.description,
    required this.recommendation,
    required this.username,
    required this.ipAddress,
    required this.count,
    required this.firstSeen,
    required this.lastSeen,
  });

  final String rule;
  final String severity;
  final String title;
  final String description;
  final String recommendation;
  final String? username;
  final String? ipAddress;
  final int count;
  final DateTime firstSeen;
  final DateTime lastSeen;

  factory CyberAlert.fromJson(Map<String, dynamic> json) {
    return CyberAlert(
      rule: json['rule'] as String,
      severity: json['severity'] as String,
      title: json['title'] as String,
      description: json['description'] as String,
      recommendation: json['recommendation'] as String,
      username: json['username'] as String?,
      ipAddress: json['ip_address'] as String?,
      count: json['count'] as int,
      firstSeen: DateTime.parse(json['first_seen'] as String),
      lastSeen: DateTime.parse(json['last_seen'] as String),
    );
  }
}

class CyberAlerts {
  const CyberAlerts({
    required this.totalLogs,
    required this.demoLogs,
    required this.counts,
    required this.alerts,
    required this.disclaimer,
  });

  final int totalLogs;
  final int demoLogs;
  final Map<String, int> counts;
  final List<CyberAlert> alerts;
  final String disclaimer;

  factory CyberAlerts.fromJson(Map<String, dynamic> json) {
    final rawCounts = json['counts'] as Map<String, dynamic>;
    return CyberAlerts(
      totalLogs: json['total_logs'] as int,
      demoLogs: json['demo_logs'] as int,
      counts: {
        for (final e in rawCounts.entries) e.key: e.value as int,
      },
      alerts: (json['alerts'] as List<dynamic>)
          .map((e) => CyberAlert.fromJson(e as Map<String, dynamic>))
          .toList(),
      disclaimer: json['disclaimer'] as String,
    );
  }
}
