import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../api/api_client.dart';
import '../theme.dart';

/// Shows a CSV export as text you can copy into Acode, a notes app, or a spreadsheet.
/// Vault files are never exported.
class ExportScreen extends StatefulWidget {
  const ExportScreen({super.key, required this.api, required this.isAdmin});

  final ApiClient api;
  final bool isAdmin;

  @override
  State<ExportScreen> createState() => _ExportScreenState();
}

class _ExportScreenState extends State<ExportScreen> {
  late String _dataset;
  String? _csv;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _dataset = 'documents';
  }

  List<(String, String)> get _options => [
        ('documents', 'Documents'),
        ('alerts', 'Cyber alerts'),
        if (widget.isAdmin) ('audit', 'Audit log'),
      ];

  Future<void> _load() async {
    setState(() {
      _busy = true;
      _error = null;
      _csv = null;
    });
    try {
      final text = await widget.api.exportCsv(_dataset);
      setState(() => _csv = text);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (_) {
      setState(() => _error = 'Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _copy() async {
    final text = _csv;
    if (text == null) return;
    await Clipboard.setData(ClipboardData(text: text));
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Copied. Paste it into your spreadsheet or notes.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Export data')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<String>(
            value: _dataset,
            decoration: const InputDecoration(labelText: 'What to export'),
            items: [
              for (final o in _options) DropdownMenuItem(value: o.$1, child: Text(o.$2)),
            ],
            onChanged: (v) => setState(() => _dataset = v ?? _dataset),
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: _busy ? null : _load,
            icon: const Icon(Icons.table_chart_outlined),
            label: Text(_busy ? 'Loading…' : 'Load CSV'),
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AegisTheme.statusRed)),
          ],
          if (_csv != null) ...[
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _copy,
              icon: const Icon(Icons.copy),
              label: const Text('Copy to clipboard'),
            ),
            const SizedBox(height: 12),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: SelectableText(
                  _csv!,
                  style: theme.textTheme.bodySmall?.copyWith(fontFamily: 'monospace'),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
