import 'dart:convert';

import 'package:aegis_app/api/api_client.dart';
import 'package:aegis_app/main.dart';
import 'package:aegis_app/screens/login_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _summaryJson = {
  'total_events': 3,
  'demo_events': 3,
  'by_category': [
    {'category': 'cyber', 'count': 2},
    {'category': 'global', 'count': 1},
  ],
  'latest': [
    {
      'id': 1,
      'title': 'DEMO: Sample login anomaly',
      'summary': 'Fictional sample row.',
      'category': 'cyber',
      'source_name': 'DEMO SOURCE',
      'source_url': null,
      'latitude': 40.7,
      'longitude': -74.0,
      'occurred_at': '2026-11-21T10:00:00Z',
      'is_demo': true,
    },
  ],
};

void main() {
  testWidgets('app opens on the sign-in screen', (tester) async {
    await tester.pumpWidget(const AegisApp());

    expect(find.byType(LoginScreen), findsOneWidget);
    expect(find.text('Base URL'), findsOneWidget);
  });

  testWidgets('Command Center shows demo summary and latest events', (tester) async {
    final mock = MockClient((request) async {
      // Wrong path or missing token returns 500, so the UI shows an error and the test fails.
      if (request.url.path != '/api/command/summary' ||
          request.headers['Authorization'] != 'Bearer test-token') {
        return http.Response('unexpected request', 500);
      }
      return http.Response(
        jsonEncode(_summaryJson),
        200,
        headers: {'content-type': 'application/json'},
      );
    });
    final api = ApiClient(
      baseUrl: 'http://test.local',
      client: mock,
      token: 'test-token',
    );

    await tester.pumpWidget(MaterialApp(
      home: AegisShell(
        api: api,
        onSignOut: () {},
        mode: ThemeMode.dark,
        onToggleTheme: () {},
      ),
    ));
    await tester.pumpAndSettle();

    expect(find.textContaining('DEMO DATA: 3 of 3'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Latest events'),
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    expect(find.text('Latest events'), findsOneWidget);
    expect(find.text('DEMO: Sample login anomaly'), findsOneWidget);
  });

  testWidgets('shows retry when the server is unreachable', (tester) async {
    final mock = MockClient((request) async {
      throw http.ClientException('connection refused');
    });
    final api = ApiClient(
      baseUrl: 'http://test.local',
      client: mock,
      token: 'test-token',
    );

    await tester.pumpWidget(MaterialApp(
      home: AegisShell(
        api: api,
        onSignOut: () {},
        mode: ThemeMode.dark,
        onToggleTheme: () {},
      ),
    ));
    await tester.pumpAndSettle();

    expect(find.text('Retry'), findsOneWidget);
  });
}
