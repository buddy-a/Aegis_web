import 'dart:convert';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/cyber_alerts.dart';
import '../theme.dart';
import '../util/format.dart';

/// Cyber Defense tab: import authorised login logs (JSON), then review the alerts they raise.
class CyberScreen extends StatefulWidget {
  const CyberScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<CyberScreen> createState() => _CyberScreenState();
}

class _CyberScreenState extends State<CyberScreen> {
  late Future<CyberAlerts> _future;
  bool _importing = false;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchCyberAlerts();
  }

  Future<void> _reload() async {
    final next = widget.api.fetchCyberAlerts();
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // FutureBuilder shows the error.
    }
  }

  void _toast(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _import() async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['json'],
      withData: true,
    );
    final file = result?.files.single;
    final bytes = file?.bytes;
    if (file == null) return;
    if (bytes == null) {
      _toast('Could not read that file. Try another one.');
      return;
    }

    setState(() => _importing = true);
    try {
      final accepted = await widget.api.importCyberLogs(utf8.decode(bytes));
      _toast('Imported $accepted login events');
      await _reload();
    } on ApiException catch (e) {
      _toast(e.message);
    } on FormatException {
      _toast('File is not valid UTF-8 text');
    } catch (_) {
      _toast('Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _importing = false);
    }
  }

  void _showDetail(CyberAlert a) {
    final theme = Theme.of(context);
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (context) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _SeverityBadge(severity: a.severity),
            const SizedBox(height: 10),
            Text(a.title, style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            Text(a.description),
            const SizedBox(height: 12),
            Text('Recommended action', style: theme.textTheme.labelLarge),
            const SizedBox(height: 4),
            Text(a.recommendation),
            const SizedBox(height: 12),
            Text(
              'Seen ${a.count} time(s), ${formatDateTime(a.firstSeen)} to ${formatDateTime(a.lastSeen)}',
              style: theme.textTheme.labelSmall,
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  'Authorised login logs only (JSON). Alerts are leads to review, not proof of an attack.',
                  style: theme.textTheme.labelSmall,
                ),
              ),
              const SizedBox(width: 8),
              FilledButton.icon(
                onPressed: _importing ? null : _import,
                icon: _importing
                    ? const SizedBox(
                        height: 16,
                        width: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.file_upload_outlined),
                label: const Text('Import'),
              ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<CyberAlerts>(
            future: _future,
            builder: (context, snap) {
              if (snap.connectionState != ConnectionState.done) {
                return const LoadingView();
              }
              if (snap.hasError) {
                final err = snap.error;
                final message = err is ApiException
                    ? err.message
                    : 'Cannot reach the server. Try again.';
                return _ErrorView(message: message, onRetry: _reload);
              }
              final data = snap.data!;
              return RefreshIndicator(
                onRefresh: _reload,
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 16),
                  children: [
                    if (data.demoLogs > 0)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Chip(
                          avatar: const Icon(Icons.science_outlined, size: 16),
                          label: Text(
                            'DEMO DATA: ${data.demoLogs} of ${data.totalLogs} logs are sample rows',
                          ),
                        ),
                      ),
                    Row(
                      children: [
                        for (final sev in const ['high', 'medium', 'low'])
                          Expanded(
                            child: Card(
                              child: Padding(
                                padding: const EdgeInsets.symmetric(vertical: 12),
                                child: Column(
                                  children: [
                                    Text('${data.counts[sev] ?? 0}',
                                        style: theme.textTheme.headlineSmall
                                            ?.copyWith(color: _severityColor(sev))),
                                    const SizedBox(height: 4),
                                    Text(sev.toUpperCase(), style: theme.textTheme.labelSmall),
                                  ],
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text('${data.totalLogs} login events analysed',
                        style: theme.textTheme.labelSmall),
                    const SizedBox(height: 12),
                    if (data.totalLogs == 0)
                      const _EmptyNote(
                        message: 'No logs imported yet. Import a JSON file of login events, '
                            'or run python -m app.seed on the backend for demo logs.',
                      )
                    else if (data.alerts.isEmpty)
                      const _EmptyNote(message: 'No alerts from the imported logs.')
                    else
                      for (final a in data.alerts)
                        Card(
                          child: ListTile(
                            leading: _SeverityBadge(severity: a.severity, compact: true),
                            title: Text(a.title, maxLines: 2, overflow: TextOverflow.ellipsis),
                            subtitle: Text(
                              '${a.count} event(s) · ${formatDateTime(a.lastSeen)}',
                              style: theme.textTheme.labelSmall,
                            ),
                            trailing: const Icon(Icons.chevron_right),
                            onTap: () => _showDetail(a),
                          ),
                        ),
                  ],
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}

Color _severityColor(String severity) {
  switch (severity) {
    case 'high':
      return Colors.redAccent;
    case 'medium':
      return Colors.amberAccent;
    default:
      return AegisTheme.cyan;
  }
}

class _SeverityBadge extends StatelessWidget {
  const _SeverityBadge({required this.severity, this.compact = false});

  final String severity;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final color = _severityColor(severity);
    return Container(
      padding: EdgeInsets.symmetric(horizontal: compact ? 6 : 10, vertical: compact ? 4 : 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.15),
        border: Border.all(color: color.withValues(alpha: 0.6)),
        borderRadius: BorderRadius.circular(6),
      ),
      child: Text(
        severity.toUpperCase(),
        style: TextStyle(color: color, fontSize: compact ? 10 : 12, fontWeight: FontWeight.w600),
      ),
    );
  }
}

class _EmptyNote extends StatelessWidget {
  const _EmptyNote({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Text(message, textAlign: TextAlign.center),
    );
  }
}

class _ErrorView extends StatelessWidget {
  const _ErrorView({required this.message, required this.onRetry});

  final String message;
  final Future<void> Function() onRetry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(message,
                textAlign: TextAlign.center,
                style: TextStyle(color: theme.colorScheme.error)),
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
