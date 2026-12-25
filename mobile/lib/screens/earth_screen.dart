import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/earth.dart';
import '../theme.dart';
import '../util/format.dart';

/// Earth Observer: environment events from the public USGS feed, plus a point-based analysis.
/// Opened from the Globe tab. Nothing is shown unless it came from the server.
class EarthScreen extends StatefulWidget {
  const EarthScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<EarthScreen> createState() => _EarthScreenState();
}

class _EarthScreenState extends State<EarthScreen> {
  int _days = 30;
  bool _syncing = false;
  late Future<List<EarthEvent>> _future;

  final _lat = TextEditingController();
  final _lon = TextEditingController();
  final _radius = TextEditingController(text: '200');
  AreaAnalysis? _analysis;
  String? _analysisError;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchEarthEvents(days: _days);
  }

  @override
  void dispose() {
    _lat.dispose();
    _lon.dispose();
    _radius.dispose();
    super.dispose();
  }

  void _toast(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  void _setDays(int days) {
    setState(() {
      _days = days;
      _future = widget.api.fetchEarthEvents(days: days);
    });
  }

  Future<void> _reload() async {
    final next = widget.api.fetchEarthEvents(days: _days);
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // FutureBuilder shows the error.
    }
  }

  Future<void> _sync() async {
    setState(() => _syncing = true);
    try {
      final inserted = await widget.api.syncEarthFeed();
      _toast(inserted == 0
          ? 'Feed checked: nothing new'
          : 'Feed checked: $inserted new event(s) added');
      await _reload();
    } on ApiException catch (e) {
      _toast(e.message);
    } catch (_) {
      _toast('Cannot reach the server. Try again.');
    } finally {
      if (mounted) setState(() => _syncing = false);
    }
  }

  Future<void> _analyse() async {
    final lat = double.tryParse(_lat.text.trim());
    final lon = double.tryParse(_lon.text.trim());
    final radius = double.tryParse(_radius.text.trim());
    if (lat == null || lon == null || lat.abs() > 90 || lon.abs() > 180) {
      setState(() {
        _analysis = null;
        _analysisError = 'Enter a latitude (-90 to 90) and longitude (-180 to 180).';
      });
      return;
    }
    if (radius == null || radius <= 0 || radius > 20000) {
      setState(() {
        _analysis = null;
        _analysisError = 'Radius must be between 1 and 20000 km.';
      });
      return;
    }
    try {
      final result = await widget.api.analyseEarthArea(
        lat: lat,
        lon: lon,
        radiusKm: radius,
        days: _days,
      );
      setState(() {
        _analysis = result;
        _analysisError = null;
      });
    } on ApiException catch (e) {
      setState(() {
        _analysis = null;
        _analysisError = e.message;
      });
    } catch (_) {
      setState(() {
        _analysis = null;
        _analysisError = 'Cannot reach the server. Try again.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Earth Observer')),
      body: RefreshIndicator(
        onRefresh: _reload,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Text(
                  'Public disaster data from the USGS earthquake feed. '
                  'Nothing is invented: if the feed is unreachable, you get an error, not sample data.',
                  style: theme.textTheme.labelSmall,
                ),
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: SegmentedButton<int>(
                    segments: const [
                      ButtonSegment(value: 7, label: Text('7 days')),
                      ButtonSegment(value: 30, label: Text('30 days')),
                    ],
                    selected: {_days},
                    onSelectionChanged: (s) => _setDays(s.first),
                  ),
                ),
                const SizedBox(width: 8),
                FilledButton.icon(
                  onPressed: _syncing ? null : _sync,
                  icon: _syncing
                      ? const SizedBox(
                          height: 16,
                          width: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.sync),
                  label: const Text('Sync feed'),
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text('Area analysis', style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _lat,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                    decoration: const InputDecoration(labelText: 'Latitude'),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: TextField(
                    controller: _lon,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                    decoration: const InputDecoration(labelText: 'Longitude'),
                  ),
                ),
                const SizedBox(width: 8),
                SizedBox(
                  width: 90,
                  child: TextField(
                    controller: _radius,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(labelText: 'km'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: _analyse,
              icon: const Icon(Icons.radar),
              label: const Text('Analyse this area'),
            ),
            if (_analysisError != null) ...[
              const SizedBox(height: 8),
              Text(_analysisError!, style: TextStyle(color: theme.colorScheme.error)),
            ],
            if (_analysis != null) ...[
              const SizedBox(height: 8),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('${_analysis!.eventCount} reported event(s) in the last $_days days',
                          style: theme.textTheme.titleSmall),
                      const SizedBox(height: 4),
                      Text(_analysis!.maxMagnitude == null
                          ? 'No magnitude data in this area.'
                          : 'Largest magnitude: ${_analysis!.maxMagnitude!.toStringAsFixed(1)}'),
                      if (_analysis!.nearestTitle != null)
                        Text('Nearest: ${_analysis!.nearestTitle} '
                            '(${_analysis!.nearestDistanceKm} km)'),
                      const SizedBox(height: 8),
                      Text(_analysis!.disclaimer, style: theme.textTheme.labelSmall),
                    ],
                  ),
                ),
              ),
            ],
            const SizedBox(height: 16),
            Text('Events', style: theme.textTheme.titleMedium),
            const SizedBox(height: 8),
            FutureBuilder<List<EarthEvent>>(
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
                  return Column(
                    children: [
                      Text(message, style: TextStyle(color: theme.colorScheme.error)),
                      const SizedBox(height: 8),
                      OutlinedButton.icon(
                        onPressed: _reload,
                        icon: const Icon(Icons.refresh),
                        label: const Text('Retry'),
                      ),
                    ],
                  );
                }
                final events = snap.data!;
                if (events.isEmpty) {
                  return const Padding(
                    padding: EdgeInsets.all(16),
                    child: Text(
                      'No environment events in this period. Tap "Sync feed" to check the public source.',
                      textAlign: TextAlign.center,
                    ),
                  );
                }
                return Column(
                  children: [
                    for (final e in events)
                      Card(
                        child: ListTile(
                          leading: Icon(
                            e.isDemo ? Icons.science_outlined : Icons.public,
                            color: AegisTheme.cyan,
                          ),
                          title: Text(e.title, maxLines: 2, overflow: TextOverflow.ellipsis),
                          subtitle: Text(
                            '${e.sourceName} · ${formatDateTime(e.occurredAt)}'
                            '${e.distanceKm != null ? ' · ${e.distanceKm} km away' : ''}\n'
                            '${e.summary}',
                            style: theme.textTheme.labelSmall,
                          ),
                          isThreeLine: true,
                        ),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}
