import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/vault_file.dart';
import '../theme.dart';
import '../util/format.dart';

const _categories = ['evidence', 'reports', 'contacts', 'other'];

/// Secure Vault tab: encrypted storage on the server, filtered by category.
/// Downloads are API-only for now. Saving files to the phone comes in a later phase.
class VaultScreen extends StatefulWidget {
  const VaultScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<VaultScreen> createState() => _VaultScreenState();
}

class _VaultScreenState extends State<VaultScreen> {
  String? _filter;
  String _uploadCategory = 'other';
  bool _busy = false;
  late Future<List<VaultFile>> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchVaultFiles(category: _filter);
  }

  Future<void> _reload() async {
    final next = widget.api.fetchVaultFiles(category: _filter);
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // FutureBuilder shows the error.
    }
  }

  void _select(String? category) {
    setState(() {
      _filter = category;
      _future = widget.api.fetchVaultFiles(category: category);
    });
  }

  void _toast(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _upload() async {
    final result = await FilePicker.platform.pickFiles(withData: true);
    final file = result?.files.single;
    if (file == null) return;
    final bytes = file.bytes;
    if (bytes == null) {
      _toast('Could not read that file. Try another one.');
      return;
    }

    setState(() => _busy = true);
    try {
      final saved = await widget.api.uploadVaultFile(file.name, bytes, _uploadCategory);
      _toast('Stored ${saved.filename} (encrypted)');
      await _reload();
    } on ApiException catch (e) {
      _toast(e.message);
    } catch (_) {
      _toast('Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _showDetail(VaultFile f) {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (sheetContext) => _FileSheet(
        api: widget.api,
        file: f,
        onChanged: () {
          Navigator.of(sheetContext).pop();
          _reload();
        },
        onToast: _toast,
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
                child: DropdownButton<String>(
                  isExpanded: true,
                  value: _uploadCategory,
                  items: [
                    for (final c in _categories)
                      DropdownMenuItem(value: c, child: Text('Upload as: $c')),
                  ],
                  onChanged: (v) => setState(() => _uploadCategory = v ?? 'other'),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton.icon(
                onPressed: _busy ? null : _upload,
                icon: _busy
                    ? const SizedBox(
                        height: 16,
                        width: 16,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.lock_outline),
                label: const Text('Store'),
              ),
            ],
          ),
        ),
        SizedBox(
          height: 52,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            children: [
              ChoiceChip(
                label: const Text('All'),
                selected: _filter == null,
                onSelected: (_) => _select(null),
              ),
              for (final c in _categories)
                Padding(
                  padding: const EdgeInsets.only(left: 8),
                  child: ChoiceChip(
                    label: Text(c),
                    selected: _filter == c,
                    onSelected: (_) => _select(c),
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<VaultFile>>(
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
                        Text(message,
                            textAlign: TextAlign.center,
                            style: TextStyle(color: theme.colorScheme.error)),
                        const SizedBox(height: 12),
                        OutlinedButton.icon(
                          onPressed: _reload,
                          icon: const Icon(Icons.refresh),
                          label: const Text('Retry'),
                        ),
                      ],
                    ),
                  ),
                );
              }
              final files = snap.data!;
              if (files.isEmpty) {
                return const Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: Text(
                      'The vault is empty.\nStore a file and it is encrypted on the server before it is saved.',
                      textAlign: TextAlign.center,
                    ),
                  ),
                );
              }
              return RefreshIndicator(
                onRefresh: _reload,
                child: ListView.builder(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 16),
                  itemCount: files.length,
                  itemBuilder: (context, i) {
                    final f = files[i];
                    return Card(
                      child: ListTile(
                        leading: Icon(
                          f.isOwner ? Icons.lock : Icons.lock_open_outlined,
                          color: AegisTheme.cyan,
                        ),
                        title: Text(f.filename, maxLines: 1, overflow: TextOverflow.ellipsis),
                        subtitle: Text(
                          '${f.category.toUpperCase()} · '
                          '${(f.sizeBytes / 1024).toStringAsFixed(1)} KB · '
                          '${f.isOwner ? 'you own it' : 'shared by ${f.owner}'}\n'
                          '${formatDateTime(f.createdAt)}',
                          style: theme.textTheme.labelSmall,
                        ),
                        isThreeLine: true,
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => _showDetail(f),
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

class _FileSheet extends StatefulWidget {
  const _FileSheet({
    required this.api,
    required this.file,
    required this.onChanged,
    required this.onToast,
  });

  final ApiClient api;
  final VaultFile file;
  final VoidCallback onChanged;
  final void Function(String) onToast;

  @override
  State<_FileSheet> createState() => _FileSheetState();
}

class _FileSheetState extends State<_FileSheet> {
  bool _working = false;

  Future<void> _showAudit() async {
    try {
      final trail = await widget.api.fetchVaultAudit(widget.file.id);
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Audit trail'),
          content: SizedBox(
            width: double.maxFinite,
            child: trail.isEmpty
                ? const Text('No entries.')
                : ListView(
                    shrinkWrap: true,
                    children: [
                      for (final t in trail)
                        ListTile(
                          dense: true,
                          title: Text('${t.action} by ${t.actor}'),
                          subtitle: Text(formatDateTime(t.createdAt)),
                        ),
                    ],
                  ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Close'),
            ),
          ],
        ),
      );
    } on ApiException catch (e) {
      widget.onToast(e.message);
    } catch (_) {
      widget.onToast('Cannot reach the server. Try again.');
    }
  }

  Future<void> _delete() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Delete this file?'),
        content: const Text('The encrypted file and all sharing are removed. The audit trail is kept.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok != true) return;

    setState(() => _working = true);
    try {
      await widget.api.deleteVaultFile(widget.file.id);
      widget.onToast('Deleted ${widget.file.filename}');
      widget.onChanged();
    } on ApiException catch (e) {
      widget.onToast(e.message);
    } catch (_) {
      widget.onToast('Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _working = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final f = widget.file;
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(f.filename, style: theme.textTheme.titleMedium),
          const SizedBox(height: 4),
          Text('${f.category.toUpperCase()} · ${(f.sizeBytes / 1024).toStringAsFixed(1)} KB',
              style: theme.textTheme.labelSmall),
          const SizedBox(height: 12),
          Text('Owner: ${f.owner}'),
          const SizedBox(height: 4),
          Text(f.sharedWith.isEmpty
              ? 'Shared with: nobody'
              : 'Shared with: ${f.sharedWith.join(', ')}'),
          const SizedBox(height: 12),
          const Text(
            'Downloads are available through the API only for now.',
            style: TextStyle(fontSize: 12),
          ),
          const SizedBox(height: 16),
          if (f.isOwner) ...[
            OutlinedButton.icon(
              onPressed: _working ? null : _showAudit,
              icon: const Icon(Icons.history),
              label: const Text('View audit trail'),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: _working ? null : _delete,
              icon: const Icon(Icons.delete_outline),
              label: const Text('Delete file'),
            ),
          ] else
            Text(
              'Only the owner can see the audit trail or delete this file.',
              style: theme.textTheme.labelSmall,
            ),
        ],
      ),
    );
  }
}
