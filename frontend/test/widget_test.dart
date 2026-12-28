import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:onboarding_ui/api.dart';
import 'package:onboarding_ui/main.dart';
import 'package:onboarding_ui/models.dart';

/// A tiny in-memory server for one case.
class FakeServer {
  bool offline = false;
  List<Json> cases = [_summary(null, null)];
  String runStatus = 'AWAITING_REVIEW';
  int runRequests = 0;
  final List<Json> decisions = [];

  static Json _summary(String? runId, String? runStatus) => {
    'id': 'CASE-007',
    'status': 'NEW',
    'customer_type': 'INDIVIDUAL',
    'full_name': 'Marcus Fennimore',
    'latest_run_id': runId,
    'latest_run_status': runStatus,
  };

  late final Api api = Api(client: MockClient(_handle));

  Future<http.Response> _handle(http.Request request) async {
    if (offline) throw http.ClientException('offline');
    final path = request.url.path;
    final Object body;
    if (path == '/api/cases') {
      body = cases;
    } else if (path == '/api/cases/CASE-007') {
      final sample = File('../samples/case-007.json').readAsStringSync();
      body = {...cases.first, 'case_data': jsonDecode(sample)};
    } else if (path == '/api/cases/CASE-007/runs') {
      body = {'run_id': 'run-1'};
    } else if (path == '/api/runs/run-1/decision') {
      decisions.add(jsonDecode(request.body) as Json);
      runStatus = 'COMPLETED';
      body = {'run_id': 'run-1'};
    } else {
      runRequests++;
      body = _run();
    }
    return http.Response(jsonEncode(body), 200);
  }

  Json _run() => {
    'id': 'run-1',
    'status': runStatus,
    'error': null,
    'gate': {
      'needs_human': true,
      'reasons': ['Recommendation is REJECT'],
    },
    'agent_results': [
      {
        'agent': 'recommendation',
        'status': 'SUCCESS',
        'attempts': 1,
        'confidence': 0.95,
        'error': null,
        'findings': <Json>[],
        'output': {
          'decision': 'REJECT',
          'reasons': ['Sanctions hit'],
          'summary': 'Rejection is recommended.',
        },
      },
    ],
    'human_decision': runStatus == 'COMPLETED'
        ? {'decision': 'REJECT', 'reviewer': 'Asha', 'comment': ''}
        : null,
    'action': runStatus == 'COMPLETED'
        ? {'action': 'REJECTED', 'decided_by': 'HUMAN'}
        : null,
    'audit_trail': [
      {
        'event_type': 'SUPERVISOR_ROUTED',
        'actor': 'supervisor',
        'details': {'next': 'risk_agent', 'reason': 'Risk not assessed yet'},
        'created_at': '2026-01-01T10:00:00Z',
      },
    ],
  };
}

Future<void> open(WidgetTester tester, FakeServer server) async {
  tester.view.physicalSize = const Size(1280, 2000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(ReviewApp(api: server.api));
  await tester.pumpAndSettle();
}

Future<void> runReview(WidgetTester tester) async {
  await tester.tap(find.text('Marcus Fennimore'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Run review'));
  await tester.pump();
  await tester.pump();
}

void main() {
  testWidgets('shows an error and recovers after a retry', (tester) async {
    final server = FakeServer()..offline = true;
    await open(tester, server);
    expect(find.textContaining('Cannot reach the server'), findsOneWidget);

    server.offline = false;
    await tester.tap(find.text('Try again'));
    await tester.pumpAndSettle();
    expect(find.text('Marcus Fennimore'), findsOneWidget);
  });

  testWidgets('shows an empty state', (tester) async {
    await open(tester, FakeServer()..cases = []);
    expect(find.textContaining('There are no cases yet'), findsOneWidget);
  });

  testWidgets('polls while running and stops when a human is needed', (
    tester,
  ) async {
    final server = FakeServer()..runStatus = 'RUNNING';
    await open(tester, server);
    await runReview(tester);
    await tester.pump(const Duration(seconds: 1));
    await tester.pump(const Duration(seconds: 1));
    expect(server.runRequests, 3);
    expect(find.text('Your decision'), findsNothing);

    server.runStatus = 'AWAITING_REVIEW';
    await tester.pump(const Duration(seconds: 1));
    await tester.pumpAndSettle();
    expect(find.text('Your decision'), findsOneWidget);
    expect(find.textContaining('Risk not assessed yet'), findsOneWidget);

    final requests = server.runRequests;
    await tester.pump(const Duration(seconds: 5));
    expect(server.runRequests, requests);
  });

  testWidgets('stops polling when the screen is closed', (tester) async {
    final server = FakeServer()..runStatus = 'RUNNING';
    await open(tester, server);
    await runReview(tester);
    await tester.pumpWidget(const SizedBox());
    final requests = server.runRequests;
    await tester.pump(const Duration(seconds: 5));
    expect(server.runRequests, requests);
  });

  testWidgets('needs a name, and a comment only when disagreeing', (
    tester,
  ) async {
    final server = FakeServer();
    await open(tester, server);
    await runReview(tester);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Approve'));
    await tester.pumpAndSettle();
    expect(find.text('Enter your name'), findsOneWidget);
    expect(find.textContaining('Explain why'), findsOneWidget);
    expect(server.decisions, isEmpty);

    await tester.enterText(find.byType(TextField).first, 'Asha');
    await tester.tap(find.text('Reject'));
    await tester.pumpAndSettle();
    expect(server.decisions, [
      {'decision': 'REJECT', 'reviewer': 'Asha', 'comment': ''},
    ]);
    expect(find.text('Final outcome'), findsOneWidget);
    expect(find.text('Decided by Asha'), findsOneWidget);
  });

  testWidgets('fits a phone without overflowing', (tester) async {
    final server = FakeServer();
    await open(tester, server);
    tester.view.physicalSize = const Size(375, 3000);
    await tester.pumpAndSettle();
    await runReview(tester);
    await tester.pumpAndSettle();
    expect(find.text('Your decision'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
