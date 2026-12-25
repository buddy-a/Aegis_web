import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/document.dart';
import '../theme.dart';
import '../util/format.dart';

/// One document: extracted entities, a timeline of dates, and a preview of the text.
class DocumentDetailScreen extends StatefulWidget {
  const DocumentDetailScreen({super.key, required this.api, required this.documentId});

  final ApiClient api;
  final int documentId;

  @override
  State<DocumentDetailScreen> createState() => _DocumentDetailScreenState();
}

class _DocumentDetailScreenState extends State<DocumentDetailScreen> {
  static const _previewChars = 2000;

  late Future<DocumentDetail> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchDocument(widget.documentId);
  }

  void _retry() {
    setState(() => _future = widget.api.fetchDocument(widget.documentId));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Document')),
      body: FutureBuilder<DocumentDetail>(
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
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(message, textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: _retry,
                      icon: const Icon(Icons.refresh),
                      label: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            );
          }
          return _DetailView(doc: snap.data!, previewChars: _previewChars);
        },
      ),
    );
  }
}

class _DetailView extends StatelessWidget {
  const _DetailView({required this.doc, required this.previewChars});

  final DocumentDetail doc;
  final int previewChars;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final preview = doc.content.length > previewChars
        ? '${doc.content.substring(0, previewChars)}…'
        : doc.content;

    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text(doc.title, style: theme.textTheme.titleLarge),
        const SizedBox(height: 4),
        Text(
          '${doc.filename} · ${formatDateTime(doc.createdAt)}',
          style: theme.textTheme.labelSmall,
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Icon(Icons.info_outline, color: theme.colorScheme.primary, size: 18),
                const SizedBox(width: 8),
                Expanded(child: Text(doc.disclaimer, style: theme.textTheme.labelSmall)),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Text('Entities', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        _EntityGroup(label: 'Emails', values: doc.emails),
        _EntityGroup(label: 'URLs', values: doc.urls),
        _EntityGroup(label: 'IP addresses', values: doc.ipAddresses),
        const SizedBox(height: 16),
        Text('Timeline', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        if (doc.timeline.isEmpty)
          const Text('No valid YYYY-MM-DD dates found.')
        else
          for (final t in doc.timeline)
            Card(
              child: ListTile(
                leading: const Icon(Icons.event_note, color: AegisTheme.cyan),
                title: Text(t.date),
                subtitle: Text(t.snippet),
                isThreeLine: false,
              ),
            ),
        const SizedBox(height: 16),
        Text('Text preview', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: SelectableText(
              preview,
              style: theme.textTheme.bodySmall?.copyWith(fontFamily: 'monospace'),
            ),
          ),
        ),
      ],
    );
  }
}

class _EntityGroup extends StatelessWidget {
  const _EntityGroup({required this.label, required this.values});

  final String label;
  final List<String> values;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('$label (${values.length})', style: theme.textTheme.labelLarge),
          const SizedBox(height: 4),
          if (values.isEmpty)
            Text('None found', style: theme.textTheme.bodySmall)
          else
            for (final v in values)
              SelectableText(v, style: theme.textTheme.bodyMedium),
        ],
      ),
    );
  }
}
