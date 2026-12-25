import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_app/widgets/aegis_widgets.dart';

void main() {
  testWidgets('EmptyState shows its title and message', (tester) async {
    await tester.pumpWidget(const MaterialApp(
      home: Scaffold(
        body: EmptyState(
          icon: Icons.inbox_outlined,
          title: 'Nothing here',
          message: 'Add something to begin',
        ),
      ),
    ));
    expect(find.text('Nothing here'), findsOneWidget);
    expect(find.text('Add something to begin'), findsOneWidget);
  });

  testWidgets('LoadingView builds and keeps animating', (tester) async {
    await tester.pumpWidget(const MaterialApp(
      home: Scaffold(body: LoadingView(rows: 2)),
    ));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byType(LoadingView), findsOneWidget);
  });
}
