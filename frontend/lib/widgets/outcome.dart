import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';
import 'decision_form.dart';

class OutcomeSection extends StatelessWidget {
  const OutcomeSection({super.key, required this.run, required this.onDecide});

  final Run run;
  final SubmitDecision onDecide;

  @override
  Widget build(BuildContext context) {
    final recommendation = run.recommendation;
    final gate = run.gate;
    final action = run.action;
    final human = run.humanDecision;
    final error = run.error;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 24,
      children: [
        if (recommendation != null)
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            spacing: 4,
            children: [
              SectionTitle(
                'AI recommendation',
                tag: Tag(
                  recommendation.decision,
                  color: _recommendationColor(recommendation.decision),
                ),
              ),
              Text(recommendation.summary),
              BulletList(recommendation.reasons),
            ],
          ),
        if (gate != null)
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            spacing: 4,
            children: [
              const SectionTitle('Policy gate'),
              Text(
                gate.needsHuman
                    ? 'A human must decide, because:'
                    : 'Every condition for automatic approval was met.',
              ),
              BulletList(gate.reasons),
            ],
          ),
        if (run.status == RunStatus.awaitingReview)
          DecisionForm(
            key: ValueKey(run.id),
            recommendation: recommendation?.decision,
            onSubmit: onDecide,
          ),
        if (action != null)
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            spacing: 4,
            children: [
              SectionTitle(
                'Final outcome',
                tag: Tag(
                  action.status.label,
                  color: caseStatusColor(action.status),
                ),
              ),
              Text(
                action.byHuman && human != null
                    ? 'Decided by ${human.reviewer}'
                    : 'Decided automatically by policy',
              ),
              if (human != null && human.comment.isNotEmpty)
                Text('Comment: ${human.comment}'),
            ],
          ),
        if (run.status == RunStatus.failed)
          ErrorMessage(text: 'The run failed. ${error ?? 'Unknown error'}'),
      ],
    );
  }

  static Color _recommendationColor(String decision) => switch (decision) {
    'APPROVE' => goodColor,
    'REJECT' => badColor,
    _ => warningColor,
  };
}
