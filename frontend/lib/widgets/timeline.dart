import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';

class Timeline extends StatelessWidget {
  const Timeline({super.key, required this.run});

  final Run run;

  @override
  Widget build(BuildContext context) {
    final muted = Theme.of(context).colorScheme.onSurfaceVariant;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(
          'Execution timeline',
          tag: Tag(run.status.label, color: _runColor(run.status)),
        ),
        const SizedBox(height: 8),
        for (final entry in run.timeline)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 5),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  entry.failed ? Icons.error : _icon(entry.type),
                  size: 20,
                  color: entry.failed ? badColor : muted,
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Wrap(
                    spacing: 12,
                    children: [
                      Text(entry.title),
                      Text(
                        entry.details,
                        style: TextStyle(
                          color: entry.failed ? badColor : muted,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                Text(entry.time, style: TextStyle(color: muted)),
              ],
            ),
          ),
        if (run.status == RunStatus.running)
          const Padding(
            padding: EdgeInsets.only(top: 8),
            child: LinearProgressIndicator(semanticsLabel: 'Run in progress'),
          ),
      ],
    );
  }

  static Color _runColor(RunStatus status) => switch (status) {
    RunStatus.running => neutralColor,
    RunStatus.awaitingReview => warningColor,
    RunStatus.completed => goodColor,
    RunStatus.failed => badColor,
  };

  static IconData _icon(String type) => switch (type) {
    'RUN_STARTED' => Icons.play_arrow,
    'AGENT_FINISHED' => Icons.smart_toy_outlined,
    'SUPERVISOR_ROUTED' => Icons.alt_route,
    'GATE_DECIDED' => Icons.policy_outlined,
    'HUMAN_DECIDED' => Icons.person_outline,
    _ => Icons.check_circle_outline,
  };
}
