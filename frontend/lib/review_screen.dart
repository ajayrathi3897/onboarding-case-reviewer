import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'models.dart';
import 'widgets/add_case_dialog.dart';
import 'widgets/case_header.dart';
import 'widgets/case_list.dart';
import 'widgets/common.dart';
import 'widgets/findings.dart';
import 'widgets/outcome.dart';
import 'widgets/timeline.dart';

class ReviewScreen extends StatefulWidget {
  const ReviewScreen({super.key, required this.api});

  final Api api;

  @override
  State<ReviewScreen> createState() => _ReviewScreenState();
}

class _ReviewScreenState extends State<ReviewScreen> {
  static const _pollInterval = Duration(seconds: 1);
  static const _wideLayout = 960.0;

  List<CaseSummary>? _cases;
  String? _casesError;

  String? _selectedId;
  CaseDetail? _detail;
  String? _detailError;

  RunMode _mode = RunMode.exceptionOnly;
  bool _starting = false;
  String? _runId;
  Run? _run;
  String? _runError;

  Timer? _timer;
  bool _polling = false;

  @override
  void initState() {
    super.initState();
    _loadCases();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _loadCases() async {
    setState(() => _casesError = null);
    try {
      final cases = await widget.api.listCases();
      if (mounted) setState(() => _cases = cases);
    } on ApiException catch (error) {
      if (mounted) setState(() => _casesError = error.message);
    }
  }

  Future<void> _selectCase(String id) async {
    _timer?.cancel();
    setState(() {
      _selectedId = id;
      _detail = null;
      _runId = null;
      _run = null;
      _runError = null;
    });
    await _loadDetail(id);
    final runId = _detail?.latestRunId;
    if (mounted && _selectedId == id && runId != null) _watchRun(runId);
  }

  Future<void> _loadDetail(String id) async {
    setState(() => _detailError = null);
    try {
      final detail = await widget.api.getCase(id);
      if (mounted && _selectedId == id) setState(() => _detail = detail);
    } on ApiException catch (error) {
      if (mounted && _selectedId == id) {
        setState(() => _detailError = error.message);
      }
    }
  }

  Future<void> _startRun(String caseId) async {
    setState(() {
      _starting = true;
      _runError = null;
    });
    try {
      final runId = await widget.api.startRun(caseId, _mode);
      if (mounted && _selectedId == caseId) {
        setState(() => _run = null);
        _watchRun(runId);
      }
    } on ApiException catch (error) {
      if (mounted && _selectedId == caseId) {
        setState(() => _runError = error.message);
      }
    } finally {
      if (mounted) setState(() => _starting = false);
    }
  }

  /// Poll a run every second until it finishes or pauses for a human.
  void _watchRun(String runId) {
    _timer?.cancel();
    setState(() => _runId = runId);
    _timer = Timer.periodic(_pollInterval, (_) => _poll());
    _poll();
  }

  Future<void> _poll() async {
    final runId = _runId;
    if (_polling || runId == null) return;
    _polling = true;
    try {
      final run = await widget.api.getRun(runId);
      if (!mounted || runId != _runId) return;
      setState(() {
        _run = run;
        _runError = null;
      });
      if (run.status != RunStatus.running) {
        _timer?.cancel();
        final caseId = _selectedId;
        await Future.wait([
          _loadCases(),
          if (caseId != null) _loadDetail(caseId),
        ]);
      }
    } on ApiException catch (error) {
      // Keep polling, so the screen recovers when the server comes back.
      if (mounted && runId == _runId) {
        setState(() => _runError = '${error.message}. Retrying…');
      }
    } finally {
      _polling = false;
    }
  }

  /// Send the decision. Return an error message, or null when it was accepted.
  Future<String?> _decide(
    ReviewerDecision decision,
    String reviewer,
    String comment,
  ) async {
    final runId = _runId;
    if (runId == null) return 'No run is selected';
    try {
      await widget.api.decide(runId, decision, reviewer, comment);
      if (mounted && runId == _runId) _watchRun(runId);
      return null;
    } on ApiException catch (error) {
      // Someone else may have decided already, so show the latest state.
      if (mounted && runId == _runId) _watchRun(runId);
      return error.message;
    }
  }

  Future<void> _addCase() async {
    final id = await showDialog<String>(
      context: context,
      builder: (_) => AddCaseDialog(api: widget.api),
    );
    if (id == null || !mounted) return;
    await _loadCases();
    if (mounted) await _selectCase(id);
  }

  @override
  Widget build(BuildContext context) {
    final list = CaseList(
      cases: _cases,
      error: _casesError,
      selectedId: _selectedId,
      onSelect: _selectCase,
      onRetry: _loadCases,
    );
    return Scaffold(
      appBar: AppBar(
        title: const Text('Case reviewer'),
        actions: [
          FilledButton.tonalIcon(
            onPressed: _addCase,
            icon: const Icon(Icons.add),
            label: const Text('Add case'),
          ),
          const SizedBox(width: 16),
        ],
      ),
      body: LayoutBuilder(
        builder: (context, constraints) {
          if (constraints.maxWidth >= _wideLayout) {
            return Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SizedBox(width: 320, child: SingleChildScrollView(child: list)),
                const VerticalDivider(width: 1),
                Expanded(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(24),
                    child: _buildCase(),
                  ),
                ),
              ],
            );
          }
          return SingleChildScrollView(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                list,
                const Divider(height: 1),
                Padding(padding: const EdgeInsets.all(16), child: _buildCase()),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _buildCase() {
    final id = _selectedId;
    final detail = _detail;
    final detailError = _detailError;
    final run = _run;
    final runError = _runError;

    if (id == null) {
      return const EmptyMessage(
        icon: Icons.folder_open,
        text: 'Select a case to see its details and run a review.',
      );
    }
    if (detail == null) {
      return detailError == null
          ? const LoadingIndicator()
          : ErrorMessage(text: detailError, onRetry: () => _selectCase(id));
    }

    final active =
        _starting ||
        (_runId != null && run == null) ||
        run?.status == RunStatus.running;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 24,
      children: [
        CaseHeader(
          detail: detail,
          mode: _mode,
          onModeChanged: (mode) => setState(() => _mode = mode),
          busy: active,
          awaitingReview: run?.status == RunStatus.awaitingReview,
          onRun: () => _startRun(id),
        ),
        if (runError != null) ErrorMessage(text: runError),
        if (run != null) ...[
          Timeline(run: run),
          FindingsSection(run: run),
          OutcomeSection(run: run, onDecide: _decide),
        ] else if (active)
          const LoadingIndicator()
        else
          const EmptyMessage(
            icon: Icons.play_circle_outline,
            text: 'This case has not been reviewed yet.',
          ),
      ],
    );
  }
}
