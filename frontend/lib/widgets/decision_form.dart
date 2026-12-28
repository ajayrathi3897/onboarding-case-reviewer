import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';

/// Sends a decision and returns an error message, or null when accepted.
typedef SubmitDecision =
    Future<String?> Function(
      ReviewerDecision decision,
      String reviewer,
      String comment,
    );

class DecisionForm extends StatefulWidget {
  const DecisionForm({
    super.key,
    required this.recommendation,
    required this.onSubmit,
  });

  final String? recommendation;
  final SubmitDecision onSubmit;

  @override
  State<DecisionForm> createState() => _DecisionFormState();
}

class _DecisionFormState extends State<DecisionForm> {
  final _reviewer = TextEditingController();
  final _comment = TextEditingController();
  String? _reviewerError;
  String? _commentError;
  String? _submitError;
  bool _sending = false;

  @override
  void dispose() {
    _reviewer.dispose();
    _comment.dispose();
    super.dispose();
  }

  Future<void> _submit(ReviewerDecision decision) async {
    final reviewer = _reviewer.text.trim();
    final comment = _comment.text.trim();
    final disagrees = decision.code != widget.recommendation;
    setState(() {
      _submitError = null;
      _reviewerError = reviewer.isEmpty ? 'Enter your name' : null;
      _commentError = disagrees && comment.isEmpty
          ? 'Explain why your decision differs from the recommendation'
          : null;
      _sending = _reviewerError == null && _commentError == null;
    });
    if (!_sending) return;
    final error = await widget.onSubmit(decision, reviewer, comment);
    if (!mounted) return;
    // On success the form stays disabled until the run moves on.
    if (error != null) {
      setState(() {
        _sending = false;
        _submitError = error;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final submitError = _submitError;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 12,
      children: [
        const SectionTitle('Your decision'),
        TextField(
          controller: _reviewer,
          enabled: !_sending,
          decoration: InputDecoration(
            labelText: 'Reviewer name',
            border: const OutlineInputBorder(),
            errorText: _reviewerError,
          ),
        ),
        TextField(
          controller: _comment,
          enabled: !_sending,
          minLines: 2,
          maxLines: 5,
          decoration: InputDecoration(
            labelText: 'Comment',
            helperText:
                'Required when your decision differs from the recommendation',
            border: const OutlineInputBorder(),
            errorText: _commentError,
          ),
        ),
        if (submitError != null) ErrorMessage(text: submitError),
        Wrap(
          spacing: 12,
          runSpacing: 8,
          children: [
            FilledButton(
              onPressed: _sending
                  ? null
                  : () => _submit(ReviewerDecision.approve),
              child: Text(ReviewerDecision.approve.label),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: badColor,
                foregroundColor: Colors.white,
              ),
              onPressed: _sending
                  ? null
                  : () => _submit(ReviewerDecision.reject),
              child: Text(ReviewerDecision.reject.label),
            ),
            OutlinedButton(
              onPressed: _sending
                  ? null
                  : () => _submit(ReviewerDecision.requestInfo),
              child: Text(ReviewerDecision.requestInfo.label),
            ),
          ],
        ),
      ],
    );
  }
}
