/// Typed models for the API. `dynamic` is used only while parsing JSON.
library;

typedef Json = Map<String, dynamic>;

List<T> _list<T>(dynamic json, T Function(dynamic item) parse) =>
    (json as List<dynamic>).map(parse).toList();

List<String> _strings(dynamic json) => _list(json, (item) => item as String);

enum RunMode {
  exceptionOnly('EXCEPTION_ONLY', 'Exception only'),
  humanApproval('HUMAN_APPROVAL', 'Human approval');

  const RunMode(this.code, this.label);
  final String code;
  final String label;
}

enum RunStatus {
  running('RUNNING', 'Running'),
  awaitingReview('AWAITING_REVIEW', 'Awaiting review'),
  completed('COMPLETED', 'Completed'),
  failed('FAILED', 'Failed');

  const RunStatus(this.code, this.label);
  final String code;
  final String label;

  static RunStatus parse(String code) =>
      values.firstWhere((status) => status.code == code);
}

enum CaseStatus {
  isNew('NEW', 'New'),
  approved('APPROVED', 'Approved'),
  rejected('REJECTED', 'Rejected'),
  infoRequested('INFO_REQUESTED', 'Info requested');

  const CaseStatus(this.code, this.label);
  final String code;
  final String label;

  static CaseStatus parse(String code) =>
      values.firstWhere((status) => status.code == code);
}

enum Severity {
  low('LOW'),
  medium('MEDIUM'),
  high('HIGH');

  const Severity(this.code);
  final String code;

  static Severity parse(String code) =>
      values.firstWhere((severity) => severity.code == code);
}

enum ReviewerDecision {
  approve('APPROVE', 'Approve'),
  reject('REJECT', 'Reject'),
  requestInfo('REQUEST_INFO', 'Request info');

  const ReviewerDecision(this.code, this.label);
  final String code;
  final String label;

  static ReviewerDecision parse(String code) =>
      values.firstWhere((decision) => decision.code == code);
}

enum AgentName {
  completeness('Completeness'),
  identity('Identity'),
  risk('Risk'),
  recommendation('Recommendation');

  const AgentName(this.label);
  final String label;
}

class CaseSummary {
  CaseSummary.fromJson(Json json)
    : id = json['id'] as String,
      fullName = json['full_name'] as String,
      customerType = json['customer_type'] as String,
      status = CaseStatus.parse(json['status'] as String),
      latestRunStatus = json['latest_run_status'] == null
          ? null
          : RunStatus.parse(json['latest_run_status'] as String);

  final String id;
  final String fullName;
  final String customerType;
  final CaseStatus status;
  final RunStatus? latestRunStatus;
}

class CaseDocument {
  CaseDocument.fromJson(Json json)
    : type = json['type'] as String,
      provided = json['provided'] as bool,
      expiryDate = json['expiry_date'] as String?;

  final String type;
  final bool provided;
  final String? expiryDate;
}

class CaseDetail {
  CaseDetail._({
    required this.id,
    required this.status,
    required this.latestRunId,
    required this.customerType,
    required this.fullName,
    required this.dateOfBirth,
    required this.nationality,
    required this.nameOnDocument,
    required this.dobOnDocument,
    required this.documentType,
    required this.documentExpiry,
    required this.address,
    required this.addressOnProof,
    required this.employment,
    required this.documents,
    required this.riskIndicators,
    required this.simulatedFailure,
  });

  factory CaseDetail.fromJson(Json json) {
    final data = json['case_data'] as Json;
    final profile = data['profile'] as Json;
    final identity = data['identity'] as Json;
    final address = data['address'] as Json;
    final employment = data['employment'] as Json;
    final indicators = data['risk_indicators'] as Json;
    return CaseDetail._(
      id: json['id'] as String,
      status: CaseStatus.parse(json['status'] as String),
      latestRunId: json['latest_run_id'] as String?,
      customerType: data['customer_type'] as String,
      fullName: profile['full_name'] as String,
      dateOfBirth: profile['date_of_birth'] as String,
      nationality: profile['nationality'] as String,
      nameOnDocument: identity['name_on_document'] as String,
      dobOnDocument: identity['dob_on_document'] as String,
      documentType: identity['document_type'] as String,
      documentExpiry: identity['expiry_date'] as String,
      address: [
        for (final key in ['line1', 'city', 'postal_code', 'country'])
          address[key] as String,
      ].join(', '),
      addressOnProof: address['address_on_proof'] as String?,
      employment: [
        (employment['status'] as String).replaceAll('_', ' ').toLowerCase(),
        employment['employer_or_company'] as String,
        employment['industry'] as String,
      ].where((part) => part.isNotEmpty).join(', '),
      documents: _list(
        data['documents'],
        (item) => CaseDocument.fromJson(item as Json),
      ),
      riskIndicators: [
        for (final entry in indicators.entries)
          if (entry.value as bool) entry.key,
      ],
      simulatedFailure: data['simulate_failure'] as String?,
    );
  }

  final String id;
  final CaseStatus status;
  final String? latestRunId;
  final String customerType;
  final String fullName;
  final String dateOfBirth;
  final String nationality;
  final String nameOnDocument;
  final String dobOnDocument;
  final String documentType;
  final String documentExpiry;
  final String address;
  final String? addressOnProof;
  final String employment;
  final List<CaseDocument> documents;
  final List<String> riskIndicators;
  final String? simulatedFailure;
}

class Finding {
  Finding.fromJson(Json json)
    : code = json['code'] as String,
      severity = Severity.parse(json['severity'] as String),
      message = json['message'] as String,
      evidence = json['evidence'] as String;

  final String code;
  final Severity severity;
  final String message;
  final String evidence;
}

class Recommendation {
  Recommendation.fromJson(Json json)
    : decision = json['decision'] as String,
      summary = json['summary'] as String,
      reasons = _strings(json['reasons']);

  final String decision;
  final String summary;
  final List<String> reasons;
}

class AgentResult {
  AgentResult.fromJson(Json json)
    : agent = AgentName.values.byName(json['agent'] as String),
      succeeded = json['status'] == 'SUCCESS',
      attempts = json['attempts'] as int,
      confidence = (json['confidence'] as num).toDouble(),
      error = json['error'] as String?,
      findings = _list(
        json['findings'],
        (item) => Finding.fromJson(item as Json),
      ),
      output = json['output'] as Json?;

  final AgentName agent;
  final bool succeeded;
  final int attempts;
  final double confidence;
  final String? error;
  final List<Finding> findings;
  final Json? output;

  Recommendation? get recommendation {
    final data = output;
    return agent == AgentName.recommendation && data != null
        ? Recommendation.fromJson(data)
        : null;
  }

  /// For example "Score 70 of 100, HIGH risk". Null for the other agents.
  String? get riskScore {
    final data = output;
    return agent == AgentName.risk && data != null
        ? 'Score ${data['score'] as int} of 100, ${data['level'] as String} risk'
        : null;
  }
}

class Gate {
  Gate.fromJson(Json json)
    : needsHuman = json['needs_human'] as bool,
      reasons = _strings(json['reasons']);

  final bool needsHuman;
  final List<String> reasons;
}

class HumanDecision {
  HumanDecision.fromJson(Json json)
    : decision = ReviewerDecision.parse(json['decision'] as String),
      reviewer = json['reviewer'] as String,
      comment = json['comment'] as String;

  final ReviewerDecision decision;
  final String reviewer;
  final String comment;
}

class CaseAction {
  CaseAction.fromJson(Json json)
    : status = CaseStatus.parse(json['action'] as String),
      byHuman = json['decided_by'] == 'HUMAN';

  final CaseStatus status;
  final bool byHuman;
}

/// One line of the execution timeline.
class TimelineEntry {
  TimelineEntry._({
    required this.type,
    required this.title,
    required this.details,
    required this.time,
    required this.failed,
  });

  factory TimelineEntry.fromJson(Json json, {required bool isRecheck}) {
    final type = json['event_type'] as String;
    final actor = json['actor'] as String;
    final data = json['details'] as Json;
    final created = DateTime.parse(json['created_at'] as String).toLocal();
    String two(int number) => number.toString().padLeft(2, '0');

    final (title, details) = switch (type) {
      'RUN_STARTED' => ('Run started', _modeLabel(data['mode'] as String)),
      'AGENT_FINISHED' => (
        '${AgentName.values.byName(actor).label}${isRecheck ? ' recheck' : ''}',
        '${data['status'] == 'SUCCESS' ? 'Succeeded' : 'Failed'}, '
            '${_plural(data['attempts'] as int, 'attempt')}, '
            '${data['duration_ms'] as int} ms',
      ),
      'SUPERVISOR_ROUTED' => (
        'Supervisor: ${data['reason'] as String}',
        'Next: ${(data['next'] as String).replaceAll('_', ' ')}',
      ),
      'GATE_DECIDED' => (
        'Policy gate',
        data['needs_human'] as bool ? 'Needs a human' : 'Passed automatically',
      ),
      'HUMAN_DECIDED' => (
        'Human decision by $actor',
        ReviewerDecision.parse(data['decision'] as String).label,
      ),
      'ACTION_EXECUTED' => (
        'Action executed',
        CaseStatus.parse(data['action'] as String).label,
      ),
      _ => (type, actor),
    };
    return TimelineEntry._(
      type: type,
      title: title,
      details: details,
      time:
          '${two(created.hour)}:${two(created.minute)}:${two(created.second)}',
      failed: data['status'] == 'FAILED',
    );
  }

  static String _modeLabel(String code) =>
      RunMode.values.firstWhere((mode) => mode.code == code).label;

  static String _plural(int count, String word) =>
      '$count $word${count == 1 ? '' : 's'}';

  final String type;
  final String title;
  final String details;
  final String time;
  final bool failed;
}

class Run {
  Run._({
    required this.id,
    required this.status,
    required this.error,
    required this.gate,
    required this.results,
    required this.humanDecision,
    required this.action,
    required this.timeline,
  });

  factory Run.fromJson(Json json) {
    final results = <AgentName, AgentResult>{};
    for (final item in json['agent_results'] as List<dynamic>) {
      final result = AgentResult.fromJson(item as Json);
      results[result.agent] = result; // A recheck replaces the first result.
    }

    final timeline = <TimelineEntry>[];
    var identityRuns = 0;
    for (final item in json['audit_trail'] as List<dynamic>) {
      final event = item as Json;
      if (event['event_type'] == 'AGENT_FINISHED' &&
          event['actor'] == 'identity') {
        identityRuns++;
      }
      timeline.add(
        TimelineEntry.fromJson(
          event,
          isRecheck: event['actor'] == 'identity' && identityRuns > 1,
        ),
      );
    }

    T? optional<T>(String key, T Function(Json) parse) =>
        json[key] == null ? null : parse(json[key] as Json);

    return Run._(
      id: json['id'] as String,
      status: RunStatus.parse(json['status'] as String),
      error: json['error'] as String?,
      gate: optional('gate', Gate.fromJson),
      results: results,
      humanDecision: optional('human_decision', HumanDecision.fromJson),
      action: optional('action', CaseAction.fromJson),
      timeline: timeline,
    );
  }

  final String id;
  final RunStatus status;
  final String? error;
  final Gate? gate;
  final Map<AgentName, AgentResult> results;
  final HumanDecision? humanDecision;
  final CaseAction? action;
  final List<TimelineEntry> timeline;

  Recommendation? get recommendation =>
      results[AgentName.recommendation]?.recommendation;
}
