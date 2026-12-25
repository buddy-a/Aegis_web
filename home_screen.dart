import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../models/command_summary.dart';
import '../models/news_notifications.dart';
import '../theme.dart';
import '../util/format.dart';
import '../widgets/aegis_widgets.dart';
import 'analytics_screen.dart';

/// Command Center: last 24 hours at a glance, then the event overview.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeData {
  const _HomeData(this.summary, this.day);

  final CommandSummary summary;
  final NotificationSummary? day; // null if the last-24-hours check failed
}

class _HomeScreenState extends State<HomeScreen> {
  late Future<_HomeData> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<_HomeData> _load() async {
    final summary = await widget.api.fetchSummary();
    NotificationSummary? day;
    try {
      day = await widget.api.fetchNotifications(
        DateTime.now().subtract(const Duration(hours: 24)),
      );
    } catch (_) {
      day = null; // The overview still shows; only the 24-hour row is missing.
    }
    return _HomeData(summary, day);
  }

  Future<void> _reload() async {
    final next = _load();
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // The FutureBuilder shows the error. Swallow it here so the refresh spinner stops.
    }
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<_HomeData>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const LoadingView(rows: 5);
          }
          if (snap.hasError) {
            final err = snap.error;
            final message = err is ApiException
                ? err.message
                : 'Cannot reach the server. Pull down to try again.';
            return _padded(_ErrorCard(message: message, onRetry: _reload));
          }
          final data = snap.data!;
          return _SummaryView(data: data, api: widget.api);
        },
      ),
    );
  }

  /// A ListView so pull-to-refresh works even when there is no content yet.
  Widget _padded(Widget child) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [child],
    );
  }
}

class _SummaryView extends StatelessWidget {
  const _SummaryView({required this.data, required this.api});

  final _HomeData data;
  final ApiClient api;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final summary = data.summary;
    final day = data.day;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          children: [
            const Icon(Icons.circle, size: 10, color: AegisTheme.statusGreen),
            const SizedBox(width: 8),
            Text('SYSTEM ONLINE', style: theme.textTheme.labelSmall),
          ],
        ),
        const SizedBox(height: 12),
        Text('Last 24 hours', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        if (day == null)
          const Text('Could not load the last 24 hours. Pull down to try again.')
        else
          Row(
            children: [
              Expanded(child: _StatTile(label: 'High alerts', value: '${day.highAlerts}')),
              const SizedBox(width: 8),
              Expanded(child: _StatTile(label: 'Quakes M6+', value: '${day.majorQuakes}')),
              const SizedBox(width: 8),
              Expanded(child: _StatTile(label: 'New headlines', value: '${day.news}')),
            ],
          ),
        const SizedBox(height: 8),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => AnalyticsScreen(api: api)),
            ),
            icon: const Icon(Icons.insights),
            label: const Text('Predictive analytics'),
          ),
        ),
        if (summary.demoEvents > 0)
          Chip(
            avatar: const Icon(Icons.science_outlined, size: 16),
            label: Text(
              'DEMO DATA: ${summary.demoEvents} of ${summary.totalEvents} events are sample rows',
            ),
          ),
        if (summary.totalEvents == 0) ...[
          const SizedBox(height: 8),
          const EmptyState(
            icon: Icons.travel_explore,
            title: 'No events yet',
            message: 'On the backend, run: python -m app.seed',
          ),
        ],
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(child: _StatTile(label: 'Events', value: '${summary.totalEvents}')),
            const SizedBox(width: 8),
            Expanded(child: _StatTile(label: 'Demo', value: '${summary.demoEvents}')),
            const SizedBox(width: 8),
            Expanded(
              child: _StatTile(label: 'Categories', value: '${summary.byCategory.length}'),
            ),
          ],
        ),
        const SizedBox(height: 20),
        Text('By category', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        Card(
          child: summary.byCategory.isEmpty
              ? const Padding(
                  padding: EdgeInsets.all(16),
                  child: Text('No categories yet.'),
                )
              : Column(
                  children: [
                    for (final c in summary.byCategory)
                      ListTile(
                        title: Text(c.category.toUpperCase()),
                        trailing: Text('${c.count}', style: theme.textTheme.titleMedium),
                      ),
                  ],
                ),
        ),
        const SizedBox(height: 20),
        Text('Latest events', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        if (summary.latest.isEmpty)
          const EmptyState(
            icon: Icons.inbox_outlined,
            title: 'Nothing to show yet',
            message: 'Events appear here once a feed or the seed script adds them.',
          )
        else
          for (final e in summary.latest) _EventTile(event: e),
      ],
    );
  }
}

class _StatTile extends StatelessWidget {
  const _StatTile({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
        child: Column(
          children: [
            FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                value,
                style: theme.textTheme.headlineSmall?.copyWith(color: AegisTheme.cyan),
              ),
            ),
            const SizedBox(height: 4),
            Text(label, style: theme.textTheme.labelSmall, textAlign: TextAlign.center),
          ],
        ),
      ),
    );
  }
}

class _EventTile extends StatelessWidget {
  const _EventTile({required this.event});

  final EventItem event;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: ListTile(
        title: Text(event.title, maxLines: 2, overflow: TextOverflow.ellipsis),
        subtitle: Text(
          '${event.category.toUpperCase()} · ${event.sourceName} · ${formatDateTime(event.occurredAt)}',
          style: theme.textTheme.labelSmall,
        ),
        leading: Icon(
          event.isDemo ? Icons.science_outlined : Icons.article_outlined,
          color: AegisTheme.cyan,
        ),
      ),
    );
  }
}

class _ErrorCard extends StatelessWidget {
  const _ErrorCard({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(message, style: TextStyle(color: theme.colorScheme.error)),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: () => onRetry(),
              icon: const Icon(Icons.refresh),
              label: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}
