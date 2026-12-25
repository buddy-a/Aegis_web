import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/document.dart';
import '../theme.dart';
import '../util/format.dart';
import 'document_detail_screen.dart';
import 'graph_screen.dart';

/// Investigate tab: upload a plain-text file, then browse the documents and their extractions.
class InvestigateScreen extends StatefulWidget {
  const InvestigateScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<InvestigateScreen> createState() => _InvestigateScreenState();
}

class _InvestigateScreenState extends State<InvestigateScreen> {
  late Future<List<DocumentSummary>> _future;
  bool _uploading = false;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchDocuments();
  }

  Future<void> _reload() async {
    final next = widget.api.fetchDocuments();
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

  Future<void> _upload() async {
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['txt', 'md', 'csv', 'log'],
      withData: true,
    );
    final file = result?.files.single;
    if (file == null) return;
    final bytes = file.bytes;
    if (bytes == null) {
      _toast('Could not read that file. Try another one.');
      return;
    }

    setState(() => _uploading = true);
    try {
      final doc = await widget.api.uploadDocument(file.name, bytes);
      _toast('Uploaded ${doc.filename}: ${doc.timeline.length} dates, '
          '${doc.emails.length + doc.urls.length + doc.ipAddresses.length} entities found');
      await _reload();
    } on ApiException catch (e) {
      _toast(e.message);
    } catch (_) {
      _toast('Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _open(DocumentSummary doc) async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => DocumentDetailScreen(api: widget.api, documentId: doc.id),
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
                  'Plain text only (.txt, .md, .csv, .log), up to 1 MB.',
                  style: theme.textTheme.labelSmall,
                ),
              ),
              IconButton(
                tooltip: 'Intelligence graph',
                icon: const Icon(Icons.hub_outlined),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => GraphScreen(api: widget.api)),
                ),
              ),
              const SizedBox(width: 4),
              FilledButton.icon(
                onPressed: _uploading ? null : _upload,
                icon: _uploading
                    ? const SizedBox(
                        height: 16,
                        width: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.upload_file),
                label: const Text('Upload'),
              ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<DocumentSummary>>(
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
              final docs = snap.data!;
              if (docs.isEmpty) {
                return const _EmptyView();
              }
              return RefreshIndicator(
                onRefresh: _reload,
                child: ListView.builder(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 16),
                  itemCount: docs.length,
                  itemBuilder: (context, i) {
                    final doc = docs[i];
                    return Card(
                      child: ListTile(
                        leading: const Icon(Icons.description_outlined, color: AegisTheme.cyan),
                        title: Text(doc.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                        subtitle: Text(
                          '${doc.filename} · ${(doc.sizeBytes / 1024).toStringAsFixed(1)} KB · '
                          '${formatDateTime(doc.createdAt)}',
                          style: theme.textTheme.labelSmall,
                        ),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => _open(doc),
                      ),
                    );
                  },
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}

class _EmptyView extends StatelessWidget {
  const _EmptyView();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Padding(
        padding: EdgeInsets.all(24),
        child: Text(
          'No documents yet.\nUpload a text file to pull out emails, links, IP addresses and dates.',
          textAlign: TextAlign.center,
        ),
      ),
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
