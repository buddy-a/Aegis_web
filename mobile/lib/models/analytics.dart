/// Models for GET /api/analytics/report. Observed facts and predictions stay in separate fields.

class ObservedWeek {
  const ObservedWeek({required this.weekStart, required this.count});

  final String weekStart;
  final int count;

  factory ObservedWeek.fromJson(Map<String, dynamic> json) {
    return ObservedWeek(
      weekStart: json['week_start'] as String,
      count: json['count'] as int,
    );
  }
}

class ForecastWeek {
  const ForecastWeek({
    required this.isPrediction,
    required this.stepsAhead,
    required this.expected,
    required this.low,
    required this.high,
  });

  final bool isPrediction;
  final int stepsAhead;
  final double expected;
  final double low;
  final double high;

  factory ForecastWeek.fromJson(Map<String, dynamic> json) {
    return ForecastWeek(
      isPrediction: json['is_prediction'] as bool,
      stepsAhead: json['steps_ahead'] as int,
      expected: (json['expected'] as num).toDouble(),
      low: (json['low'] as num).toDouble(),
      high: (json['high'] as num).toDouble(),
    );
  }
}

class Scenario {
  const Scenario({required this.name, required this.nextWeeksTotal, required this.description});

  final String name;
  final double nextWeeksTotal;
  final String description;

  factory Scenario.fromJson(Map<String, dynamic> json) {
    return Scenario(
      name: json['name'] as String,
      nextWeeksTotal: (json['next_weeks_total'] as num).toDouble(),
      description: json['description'] as String,
    );
  }
}

class RiskIndicator {
  const RiskIndicator({
    required this.name,
    required this.value,
    required this.level,
    required this.explanation,
  });

  final String name;
  final double? value;
  final String level;
  final String explanation;

  factory RiskIndicator.fromJson(Map<String, dynamic> json) {
    return RiskIndicator(
      name: json['name'] as String,
      value: (json['value'] as num?)?.toDouble(),
      level: json['level'] as String,
      explanation: json['explanation'] as String,
    );
  }
}

class AnalyticsReport {
  const AnalyticsReport({
    required this.category,
    required this.weeks,
    required this.observed,
    required this.observedTotal,
    required this.demoEventsIncluded,
    required this.trendDirection,
    required this.slopePerWeek,
    required this.rSquared,
    required this.forecast,
    required this.confidence,
    required this.confidenceReason,
    required this.scenarios,
    required this.riskIndicators,
    required this.method,
    required this.disclaimer,
  });

  final String category;
  final int weeks;
  final List<ObservedWeek> observed;
  final int observedTotal;
  final int demoEventsIncluded;
  final String trendDirection;
  final double slopePerWeek;
  final double rSquared;
  final List<ForecastWeek> forecast;
  final String confidence;
  final String confidenceReason;
  final List<Scenario> scenarios;
  final List<RiskIndicator> riskIndicators;
  final String method;
  final String disclaimer;

  factory AnalyticsReport.fromJson(Map<String, dynamic> json) {
    final trend = json['trend'] as Map<String, dynamic>;
    return AnalyticsReport(
      category: json['category'] as String,
      weeks: json['weeks'] as int,
      observed: (json['observed'] as List<dynamic>)
          .map((e) => ObservedWeek.fromJson(e as Map<String, dynamic>))
          .toList(),
      observedTotal: json['observed_total'] as int,
      demoEventsIncluded: json['demo_events_included'] as int,
      trendDirection: trend['direction'] as String,
      slopePerWeek: (trend['slope_per_week'] as num).toDouble(),
      rSquared: (trend['r_squared'] as num).toDouble(),
      forecast: (json['forecast'] as List<dynamic>)
          .map((e) => ForecastWeek.fromJson(e as Map<String, dynamic>))
          .toList(),
      confidence: json['confidence'] as String,
      confidenceReason: json['confidence_reason'] as String,
      scenarios: (json['scenarios'] as List<dynamic>)
          .map((e) => Scenario.fromJson(e as Map<String, dynamic>))
          .toList(),
      riskIndicators: (json['risk_indicators'] as List<dynamic>)
          .map((e) => RiskIndicator.fromJson(e as Map<String, dynamic>))
          .toList(),
      method: json['method'] as String,
      disclaimer: json['disclaimer'] as String,
    );
  }
}
