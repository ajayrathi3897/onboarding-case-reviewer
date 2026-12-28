import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';

class FindingsSection extends StatelessWidget {
  const FindingsSection({super.key, required this.run});

  final Run run;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    spacing: 12,
    children: [
      const SectionTitle('Findings by agent'),
      LayoutBuilder(
        builder: (context, constraints) {
          const gap = 12.0;
          final width = constraints.maxWidth >= 640
              ? (constraints.maxWidth - gap) / 2
              : constraints.maxWidth;
          return Wrap(
            spacing: gap,
            runSpacing: gap,
            children: [
              for (final agent in AgentName.values)
                SizedBox(
                  width: width,
                  child: _AgentCard(
                    agent: agent,
                    result: run.results[agent],
                    running: run.status == RunStatus.running,
                  ),
                ),
            ],
          );
        },
      ),
    ],
  );
}

class _AgentCard extends StatelessWidget {
  const _AgentCard({
    required this.agent,
    required this.result,
    required this.running,
  });

  final AgentName agent;
  final AgentResult? result;
  final bool running;

  @override
  Widget build(BuildContext context) {
    final data = result;
    final theme = Theme.of(context);
    final muted = TextStyle(color: theme.colorScheme.onSurfaceVariant);
    final riskScore = data?.riskScore;

    return Card.outlined(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          spacing: 8,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(agent.label, style: theme.textTheme.titleSmall),
                ),
                if (data == null)
                  Text(running ? 'Waiting' : 'Not run', style: muted)
                else if (data.succeeded)
                  Text(
                    'Confidence ${(data.confidence * 100).round()}%',
                    style: muted,
                  )
                else
                  const Tag('FAILED', color: badColor),
              ],
            ),
            if (riskScore != null) Text(riskScore),
            if (data != null && !data.succeeded)
              Text('${data.error} (after ${data.attempts} attempts)')
            else if (data != null && data.findings.isEmpty)
              Text('No findings', style: muted),
            if (data != null)
              for (final finding in data.findings)
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SizedBox(
                      width: 80,
                      child: Align(
                        alignment: Alignment.topLeft,
                        child: Tag(
                          finding.severity.code,
                          color: severityColor(finding.severity),
                        ),
                      ),
                    ),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(finding.message),
                          Text(finding.evidence, style: muted),
                        ],
                      ),
                    ),
                  ],
                ),
          ],
        ),
      ),
    );
  }
}
