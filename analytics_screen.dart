import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/analytics.dart';
import '../theme.dart';

const _categories = {
  'environment': 'Environment',
  'global': 'Global',
  'cyber': 'Cyber',
  'investigation': 'Investigation',
};

/// Predictive analytics. Observed facts come first. Forecasts, scenarios and confidence are
/// shown in their own clearly labelled section, marked as predictions.
class AnalyticsScreen extends StatefulWidget {
  const AnalyticsScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<AnalyticsScreen> createState() => _AnalyticsScreenState();
}

class _AnalyticsScreenState extends State<AnalyticsScreen> {
  String _category = 'environment';
  int _weeks = 12;
  late Future<AnalyticsReport> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchAnalyticsReport(category: _category, weeks: _weeks);
  }

  void _reload({String? category, int? weeks}) {
    setState(() {
      _category = category ?? _category;
      _weeks = weeks ?? _weeks;
      _future = widget.api.fetchAnalyticsReport(category: _category, weeks: _weeks);
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Predictive Analytics')),
      body: FutureBuilder<AnalyticsReport>(
        future: _future,
        builder: (context, snap) {
          final controls = _Controls(
            category: _category,
            weeks: _weeks,
            onCategory: (c) => _reload(category: c),
            onWeeks: (w) => _reload(weeks: w),
          );

          if (snap.connectionState != ConnectionState.done) {
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                controls,
                const SizedBox(height: 48),
                const LoadingView(),
              ],
            );
          }
          if (snap.hasError) {
            final err = snap.error;
            final message = err is ApiException
                ? err.message
                : 'Cannot reach the server. Try again.';
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                controls,
                const SizedBox(height: 24),
                Text(message, style: TextStyle(color: theme.colorScheme.error)),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  onPressed: () => _reload(),
                  icon: const Icon(Icons.refresh),
                  label: const Text('Retry'),
                ),
              ],
            );
          }

          final r = snap.data!;
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              controls,
              const SizedBox(height: 12),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text(r.disclaimer, style: theme.textTheme.labelSmall),
                ),
              ),
              if (r.demoEventsIncluded > 0) ...[
                const SizedBox(height: 8),
                Chip(
                  avatar: const Icon(Icons.science_outlined, size: 16),
                  label: Text('DEMO DATA: ${r.demoEventsIncluded} sample event(s) included'),
                ),
              ],
              const SizedBox(height: 16),

              // ---- OBSERVED: facts from stored records ----
              _SectionTitle('OBSERVED (facts)', theme),
              const SizedBox(height: 8),
              Text('${r.observedTotal} events in the last ${r.weeks} weeks',
                  style: theme.textTheme.bodyMedium),
              const SizedBox(height: 8),
              _WeekBars(weeks: r.observed),
              const SizedBox(height: 8),
              Text(
                'Trend: ${r.trendDirection} '
                '(${r.slopePerWeek >= 0 ? '+' : ''}${r.slopePerWeek.toStringAsFixed(2)} per week, '
                'fit R² ${r.rSquared.toStringAsFixed(2)})',
                style: theme.textTheme.labelSmall,
              ),
              const SizedBox(height: 16),

              // ---- RISK INDICATORS: derived from observed counts ----
              _SectionTitle('RISK INDICATORS (from observed counts)', theme),
              const SizedBox(height: 8),
              for (final ind in r.riskIndicators)
                Card(
                  child: ListTile(
                    leading: Icon(
                      Icons.speed,
                      color: ind.level == 'elevated'
                          ? Colors.redAccent
                          : AegisTheme.cyan,
                    ),
                    title: Text('${ind.level.toUpperCase()}'
                        '${ind.value != null ? ' · ratio ${ind.value}' : ''}'),
                    subtitle: Text(ind.explanation),
                  ),
                ),
              const SizedBox(height: 16),

              // ---- PREDICTIONS: model output, NOT facts ----
              _SectionTitle('PREDICTIONS (not facts)', theme),
              const SizedBox(height: 4),
              Text(
                'Confidence: ${r.confidence.toUpperCase()}. ${r.confidenceReason}',
                style: theme.textTheme.labelSmall,
              ),
              const SizedBox(height: 8),
              Card(
                child: Column(
                  children: [
                    for (final f in r.forecast)
                      ListTile(
                        dense: true,
                        leading: const Icon(Icons.trending_up, color: AegisTheme.cyan),
                        title: Text('+${f.stepsAhead} week(s): expected '
                            '${f.expected.toStringAsFixed(1)}'),
                        subtitle: Text('Range ${f.low.toStringAsFixed(1)} to '
                            '${f.high.toStringAsFixed(1)} · prediction'),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              Text('Scenarios (assumptions, not forecasts)', style: theme.textTheme.titleSmall),
              const SizedBox(height: 4),
              for (final s in r.scenarios)
                Card(
                  child: ListTile(
                    dense: true,
                    title: Text('${s.name.replaceAll('_', ' ')}: '
                        '${s.nextWeeksTotal.toStringAsFixed(1)} events'),
                    subtitle: Text(s.description),
                  ),
                ),
              const SizedBox(height: 12),
              Text('Method: ${r.method}', style: theme.textTheme.labelSmall),
              const SizedBox(height: 24),
            ],
          );
        },
      ),
    );
  }
}

class _Controls extends StatelessWidget {
  const _Controls({
    required this.category,
    required this.weeks,
    required this.onCategory,
    required this.onWeeks,
  });

  final String category;
  final int weeks;
  final ValueChanged<String> onCategory;
  final ValueChanged<int> onWeeks;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DropdownButton<String>(
          isExpanded: true,
          value: category,
          items: [
            for (final e in _categories.entries)
              DropdownMenuItem(value: e.key, child: Text(e.value)),
          ],
          onChanged: (v) {
            if (v != null) onCategory(v);
          },
        ),
        const SizedBox(height: 8),
        SegmentedButton<int>(
          segments: const [
            ButtonSegment(value: 8, label: Text('8 wk')),
            ButtonSegment(value: 12, label: Text('12 wk')),
            ButtonSegment(value: 26, label: Text('26 wk')),
          ],
          selected: {weeks},
          onSelectionChanged: (s) => onWeeks(s.first),
        ),
      ],
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.text, this.theme);

  final String text;
  final ThemeData theme;

  @override
  Widget build(BuildContext context) {
    return Text(text, style: theme.textTheme.titleSmall?.copyWith(color: AegisTheme.cyan));
  }
}

class _WeekBars extends StatelessWidget {
  const _WeekBars({required this.weeks});

  final List<ObservedWeek> weeks;

  @override
  Widget build(BuildContext context) {
    final maxCount = weeks.fold<int>(0, (m, w) => w.count > m ? w.count : m);
    return Column(
      children: [
        for (final w in weeks)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 2),
            child: Row(
              children: [
                SizedBox(
                  width: 92,
                  child: Text(w.weekStart, style: Theme.of(context).textTheme.labelSmall),
                ),
                Expanded(
                  child: LinearProgressIndicator(
                    value: maxCount == 0 ? 0 : w.count / maxCount,
                    minHeight: 8,
                  ),
                ),
                SizedBox(
                  width: 36,
                  child: Text('${w.count}', textAlign: TextAlign.right),
                ),
              ],
            ),
          ),
      ],
    );
  }
}
