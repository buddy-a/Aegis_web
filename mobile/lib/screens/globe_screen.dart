import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../api/api_client.dart';
import '../models/globe_event.dart';
import 'earth_screen.dart';
import '../theme.dart';
import '../util/format.dart';

/// Globe tab: category filter, an OpenStreetMap map with event pins, and a list below it.
class GlobeScreen extends StatefulWidget {
  const GlobeScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<GlobeScreen> createState() => _GlobeScreenState();
}

class _GlobeScreenState extends State<GlobeScreen> {
  // null means "all". The values match the backend category names.
  static const _filters = <String?, String>{
    null: 'All',
    'global': 'Global',
    'cyber': 'Cyber',
    'investigation': 'Investigation',
    'environment': 'Environment',
  };

  String? _category;
  late Future<List<GlobeEvent>> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchGlobeEvents(category: _category);
  }

  void _select(String? category) {
    setState(() {
      _category = category;
      _future = widget.api.fetchGlobeEvents(category: category);
    });
  }

  Future<void> _reload() async {
    final next = widget.api.fetchGlobeEvents(category: _category);
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // FutureBuilder shows the error. Swallow it here so the refresh spinner stops.
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      children: [
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(builder: (_) => EarthScreen(api: widget.api)),
            ),
            icon: const Icon(Icons.eco_outlined),
            label: const Text('Earth Observer'),
          ),
        ),
        SizedBox(
          height: 52,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            children: [
              for (final entry in _filters.entries)
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: ChoiceChip(
                    label: Text(entry.value),
                    selected: _category == entry.key,
                    onSelected: (_) => _select(entry.key),
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: FutureBuilder<List<GlobeEvent>>(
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
              final events = snap.data!;
              if (events.isEmpty) {
                return _EmptyView(category: _category);
              }
              return RefreshIndicator(
                onRefresh: _reload,
                child: ListView(
                  padding: const EdgeInsets.fromLTRB(12, 0, 12, 16),
                  children: [
                    SizedBox(height: 260, child: _EventMap(events: events)),
                    const SizedBox(height: 4),
                    Text(
                      'Map data © OpenStreetMap contributors',
                      style: theme.textTheme.labelSmall,
                      textAlign: TextAlign.right,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      '${events.length} located event${events.length == 1 ? '' : 's'}',
                      style: theme.textTheme.titleMedium,
                    ),
                    const SizedBox(height: 8),
                    for (final e in events) _GlobeTile(event: e),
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

class _EventMap extends StatelessWidget {
  const _EventMap({required this.events});

  final List<GlobeEvent> events;

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: FlutterMap(
        options: const MapOptions(
          initialCenter: LatLng(10, 20),
          initialZoom: 1.5,
          minZoom: 1,
          maxZoom: 8,
        ),
        children: [
          TileLayer(
            urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
            userAgentPackageName: 'com.aegis.app',
          ),
          MarkerLayer(
            markers: [
              for (final e in events)
                Marker(
                  point: LatLng(e.latitude, e.longitude),
                  width: 36,
                  height: 36,
                  child: GestureDetector(
                    onTap: () => ScaffoldMessenger.of(context)
                      ..hideCurrentSnackBar()
                      ..showSnackBar(SnackBar(content: Text(e.title))),
                    child: Icon(
                      e.isDemo ? Icons.science : Icons.place,
                      color: AegisTheme.cyan,
                      size: 30,
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _GlobeTile extends StatelessWidget {
  const _GlobeTile({required this.event});

  final GlobeEvent event;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      child: ListTile(
        title: Text(event.title, maxLines: 2, overflow: TextOverflow.ellipsis),
        subtitle: Text(
          '${event.category.toUpperCase()} · ${event.sourceName} · ${formatDateTime(event.occurredAt)}\n'
          '${event.latitude.toStringAsFixed(2)}, ${event.longitude.toStringAsFixed(2)}',
          style: theme.textTheme.labelSmall,
        ),
        isThreeLine: true,
        leading: Icon(
          event.isDemo ? Icons.science_outlined : Icons.article_outlined,
          color: AegisTheme.cyan,
        ),
      ),
    );
  }
}

class _EmptyView extends StatelessWidget {
  const _EmptyView({required this.category});

  final String? category;

  @override
  Widget build(BuildContext context) {
    final where = category == null ? '' : ' in this category';
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'No located events$where yet.\nOn the backend, run: python -m app.seed',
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
