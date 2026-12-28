import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'models.dart';

const apiUrl = String.fromEnvironment(
  'API_URL',
  defaultValue: 'http://localhost:8000',
);

/// An error with a message that can be shown to the user.
class ApiException implements Exception {
  ApiException(this.message);
  final String message;

  @override
  String toString() => message;
}

class Api {
  Api({http.Client? client, this.baseUrl = apiUrl})
    : _client = client ?? http.Client();

  final http.Client _client;
  final String baseUrl;

  void close() => _client.close();

  Future<List<CaseSummary>> listCases() async {
    final json = await _send('GET', '/api/cases') as List<dynamic>;
    return json.map((item) => CaseSummary.fromJson(item as Json)).toList();
  }

  Future<CaseDetail> getCase(String id) async => CaseDetail.fromJson(
    await _send('GET', '/api/cases/${Uri.encodeComponent(id)}') as Json,
  );

  /// Create a case from pasted JSON text and return its id.
  Future<String> createCase(String jsonText) async {
    final Object? body;
    try {
      body = jsonDecode(jsonText);
    } on FormatException catch (error) {
      throw ApiException('This is not valid JSON: ${error.message}');
    }
    final json = await _send('POST', '/api/cases', body: body) as Json;
    return json['id'] as String;
  }

  Future<String> startRun(String caseId, RunMode mode) async {
    final path = '/api/cases/${Uri.encodeComponent(caseId)}/runs';
    final json = await _send('POST', path, body: {'mode': mode.code}) as Json;
    return json['run_id'] as String;
  }

  Future<Run> getRun(String id) async =>
      Run.fromJson(await _send('GET', '/api/runs/$id') as Json);

  Future<void> decide(
    String runId,
    ReviewerDecision decision,
    String reviewer,
    String comment,
  ) => _send(
    'POST',
    '/api/runs/$runId/decision',
    body: {'decision': decision.code, 'reviewer': reviewer, 'comment': comment},
  );

  Future<dynamic> _send(String method, String path, {Object? body}) async {
    final request = http.Request(method, Uri.parse('$baseUrl$path'));
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    try {
      final response = await http.Response.fromStream(
        await _client.send(request),
      ).timeout(const Duration(seconds: 10));
      final dynamic json = jsonDecode(utf8.decode(response.bodyBytes));
      if (response.statusCode >= 400) {
        throw ApiException(_errorMessage(json, response.statusCode));
      }
      return json;
    } on http.ClientException {
      throw ApiException('Cannot reach the server at $baseUrl');
    } on TimeoutException {
      throw ApiException('The server took too long to answer');
    } on FormatException {
      throw ApiException('The server sent an unreadable answer');
    }
  }

  /// FastAPI sends `detail` as text, or as a list of validation errors.
  static String _errorMessage(dynamic json, int statusCode) {
    final dynamic detail = json is Json ? json['detail'] : null;
    if (detail is String) return detail;
    if (detail is List<dynamic>) {
      return detail
          .map((dynamic item) {
            final error = item as Json;
            final location = (error['loc'] as List<dynamic>).skip(1).join('.');
            return '$location: ${error['msg'] as String}';
          })
          .join('\n');
    }
    return 'The server answered with error $statusCode';
  }
}
