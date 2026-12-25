import 'package:aegis_app/models/analytics.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a report and keeps forecast flagged as prediction', () {
    final r = AnalyticsReport.fromJson({
      'category': 'environment',
      'weeks': 8,
      'observed': [
        {'week_start': '2026-11-16', 'count': 2},
        {'week_start': '2026-11-23', 'count': 0},
      ],
      'observed_total': 2,
      'demo_events_included': 0,
      'trend': {'slope_per_week': -0.5, 'r_squared': 0.4, 'direction': 'falling'},
      'forecast': [
        {'is_prediction': true, 'steps_ahead': 1, 'expected': 0, 'low': 0, 'high': 1.5},
      ],
      'confidence': 'low',
      'confidence_reason': 'Only 2 weeks of data.',
      'scenarios': [
        {'name': 'flat', 'next_weeks_total': 2.0, 'description': 'avg stays'},
      ],
      'risk_indicators': [
        {'name': 'recent_vs_prior_average', 'value': null, 'level': 'insufficient',
         'explanation': 'Need more weeks.'},
      ],
      'method': 'OLS',
      'disclaimer': 'Observed vs model output.',
    });

    expect(r.observed.length, 2);
    expect(r.forecast.single.isPrediction, isTrue);
    expect(r.trendDirection, 'falling');
    expect(r.riskIndicators.single.value, isNull);
    expect(r.confidence, 'low');
  });
}
