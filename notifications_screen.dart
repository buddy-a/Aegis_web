import 'package:flutter/material.dart';

import '../api/api_client.dart';
import '../models/news_notifications.dart';
import '../theme.dart';
import '../util/format.dart';
import '../widgets/aegis_widgets.dart';

/// Recent alerts and the stored news headlines. Analysts and admins can refresh the feeds.
class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key, required this.api, required this.canSync});

  final ApiClient api;
  final bool canSync;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  late Future<(NotificationSummary, List<NewsItem>)> _future;
  String? _message;
  bool _isError = false;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<(NotificationSummary, List<NewsItem>)> _load() async {
    final since = DateTime.now().subtract(const Duration(hours: 24));
    final summary = await widget.api.fetchNotifications(since);
    final news = await widget.api.fetchNews();
    return (summary, news);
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

  Future<void> _sync() async {
    try {
      final result = await widget.api.syncNews();
      final failed = (result['feeds_failed'] as List<dynamic>).length;
      setState(() {
        _message = 'Added ${result['inserted']} headlines.'
            '${failed > 0 ? ' $failed feed(s) could not be reached.' : ''}';
        _isError = false;
      });
      await _reload();
    } on ApiException catch (e) {
      setState(() {
        _message = e.message;
        _isError = true;
      });
    } catch (_) {
      setState(() {
        _message = 'Cannot reach the server. Try again.';
        _isError = true;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Alerts and news')),
      body: RefreshIndicator(
        onRefresh: _reload,
        child: FutureBuilder<(NotificationSummary, List<NewsItem>)>(
          future: _future,
          builder: (context, snap) {
            if (snap.connectionState != ConnectionState.done) {
              return const LoadingView();
            }
            if (snap.hasError) {
              return ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Text('${snap.error}', style: const TextStyle(color: AegisTheme.statusRed)),
                ],
              );
            }
            final (summary, news) = snap.data!;
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Last 24 hours', style: theme.textTheme.titleMedium),
                        const SizedBox(height: 8),
                        Text('High alerts: ${summary.highAlerts}'),
                        Text('Major earthquakes (M6+): ${summary.majorQuakes}'),
                        Text('New headlines: ${summary.news}'),
                        const SizedBox(height: 8),
                        for (final i in summary.latest)
                          Padding(
                            padding: const EdgeInsets.only(top: 4),
                            child: Text('• ${i.title}  (${formatDateTime(i.at)})'),
                          ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                if (widget.canSync)
                  OutlinedButton.icon(
                    onPressed: _sync,
                    icon: const Icon(Icons.sync),
                    label: const Text('Fetch latest headlines'),
                  ),
                if (_message != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    _message!,
                    style: TextStyle(
                      color: _isError ? AegisTheme.statusRed : AegisTheme.statusGreen,
                    ),
                  ),
                ],
                const SizedBox(height: 12),
                Text('Headlines', style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                if (news.isEmpty)
                  const EmptyState(
                    icon: Icons.newspaper_outlined,
                    title: 'No headlines yet',
                    message: 'An analyst or admin fetches them with the button above.',
                  ),
                for (final n in news)
                  Card(
                    child: ListTile(
                      title: Text(n.title),
                      subtitle: Text('${n.source} · ${formatDateTime(n.publishedAt)}'
                          '${n.summary.isEmpty ? '' : '\n${n.summary}'}'),
                      isThreeLine: n.summary.isNotEmpty,
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }
}
