import 'package:flutter/material.dart';

import '../widgets/aegis_widgets.dart';

import '../api/api_client.dart';
import '../models/graph.dart';
import '../theme.dart';

const _nodeTypes = ['document', 'entity', 'event', 'organisation', 'location'];

/// Relationship explorer. Shows each edge with its evidence, so every link can be traced
/// back to the document or event it came from. Pushed from the Investigate tab.
class GraphScreen extends StatefulWidget {
  const GraphScreen({super.key, required this.api});

  final ApiClient api;

  @override
  State<GraphScreen> createState() => _GraphScreenState();
}

class _GraphScreenState extends State<GraphScreen> {
  String? _typeFilter;
  late Future<GraphData> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.fetchGraph();
  }

  Future<void> _reload() async {
    final next = widget.api.fetchGraph();
    setState(() => _future = next);
    try {
      await next;
    } catch (_) {
      // FutureBuilder shows the error.
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Intelligence Graph')),
      body: FutureBuilder<GraphData>(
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

          final data = snap.data!;
          final byId = {for (final n in data.nodes) n.id: n};
          final visible = data.edges.where((e) {
            if (_typeFilter == null) return true;
            final s = byId[e.source]?.type;
            final t = byId[e.target]?.type;
            return s == _typeFilter || t == _typeFilter;
          }).toList();

          return RefreshIndicator(
            onRefresh: _reload,
            child: ListView(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 16),
              children: [
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      ChoiceChip(
                        label: const Text('All'),
                        selected: _typeFilter == null,
                        onSelected: (_) => setState(() => _typeFilter = null),
                      ),
                      for (final t in _nodeTypes)
                        Padding(
                          padding: const EdgeInsets.only(left: 8),
                          child: ChoiceChip(
                            label: Text('$t (${data.counts[t] ?? 0})'),
                            selected: _typeFilter == t,
                            onSelected: (_) => setState(() => _typeFilter = t),
                          ),
                        ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Text(data.disclaimer, style: theme.textTheme.labelSmall),
                  ),
                ),
                const SizedBox(height: 8),
                Text('${visible.length} relationship(s)', style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                if (data.nodes.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Text(
                      'Nothing to connect yet. Upload a document or run python -m app.seed.',
                      textAlign: TextAlign.center,
                    ),
                  )
                else if (visible.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Text('No relationships for this type.', textAlign: TextAlign.center),
                  )
                else
                  for (final edge in visible)
                    _EdgeCard(
                      edge: edge,
                      source: byId[edge.source],
                      target: byId[edge.target],
                    ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class _EdgeCard extends StatelessWidget {
  const _EdgeCard({required this.edge, required this.source, required this.target});

  final GraphEdge edge;
  final GraphNode? source;
  final GraphNode? target;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final demo = (source?.isDemo ?? false) || (target?.isDemo ?? false);
    return Card(
      child: ExpansionTile(
        leading: Icon(
          demo ? Icons.science_outlined : Icons.hub_outlined,
          color: AegisTheme.cyan,
        ),
        title: Text(
          '${source?.label ?? edge.source}  →  ${target?.label ?? edge.target}',
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        subtitle: Text(
          '${edge.relation} · ${edge.evidence.length} evidence item(s)',
          style: theme.textTheme.labelSmall,
        ),
        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
        expandedCrossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Sources', style: theme.textTheme.labelLarge),
          const SizedBox(height: 4),
          for (final ev in edge.evidence)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: SelectableText(
                '${ev.ref}: "${ev.excerpt}"',
                style: theme.textTheme.bodySmall,
              ),
            ),
        ],
      ),
    );
  }
}
