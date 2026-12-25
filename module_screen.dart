import 'package:flutter/material.dart';

import '../theme.dart';

class ModuleSpec {
  const ModuleSpec(
    this.label,
    this.icon,
    this.selectedIcon,
    this.title,
    this.description,
  );

  final String label;
  final IconData icon;
  final IconData selectedIcon;
  final String title;
  final String description;
}

/// Placeholder body for a module. Shows an honest "demo" label until real data exists.
class ModuleScreen extends StatelessWidget {
  const ModuleScreen({super.key, required this.spec});

  final ModuleSpec spec;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Icon(Icons.circle, size: 10, color: AegisTheme.statusGreen),
                  const SizedBox(width: 8),
                  Text('SYSTEM READY', style: theme.textTheme.labelSmall),
                ],
              ),
              const SizedBox(height: 16),
              Text(spec.title, style: theme.textTheme.titleLarge),
              const SizedBox(height: 8),
              Text(spec.description, style: theme.textTheme.bodyMedium),
              const SizedBox(height: 16),
              Chip(
                avatar: const Icon(Icons.science_outlined, size: 16),
                label: const Text('DEMO DATA: no live feed connected'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
