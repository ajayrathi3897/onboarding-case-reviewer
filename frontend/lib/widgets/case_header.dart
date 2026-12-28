import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';

class CaseHeader extends StatelessWidget {
  const CaseHeader({
    super.key,
    required this.detail,
    required this.mode,
    required this.onModeChanged,
    required this.busy,
    required this.awaitingReview,
    required this.onRun,
  });

  final CaseDetail detail;
  final RunMode mode;
  final ValueChanged<RunMode> onModeChanged;
  final bool busy;
  final bool awaitingReview;
  final VoidCallback onRun;

  @override
  Widget build(BuildContext context) {
    final failure = detail.simulatedFailure;
    final facts = <(String, String)>[
      ('Date of birth', detail.dateOfBirth),
      ('Nationality', detail.nationality),
      ('Name on ${_words(detail.documentType)}', detail.nameOnDocument),
      ('Date of birth on document', detail.dobOnDocument),
      ('Document expiry', detail.documentExpiry),
      ('Address', detail.address),
      ('Address on proof', detail.addressOnProof ?? 'Not provided'),
      ('Employment', detail.employment),
      ('Documents', detail.documents.map(_describe).join('\n')),
      (
        'Risk indicators',
        detail.riskIndicators.isEmpty
            ? 'None'
            : detail.riskIndicators.map(_words).join(', '),
      ),
      if (failure != null) ('Simulated failure (demo)', '$failure agent'),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 16,
      children: [
        Wrap(
          spacing: 12,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(
              detail.fullName,
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            Tag(detail.status.label, color: caseStatusColor(detail.status)),
            Text('${detail.id}, ${detail.customerType.toLowerCase()}'),
          ],
        ),
        LayoutBuilder(
          builder: (context, constraints) {
            final columns = (constraints.maxWidth / 260).floor().clamp(1, 4);
            const gap = 16.0;
            final width =
                (constraints.maxWidth - gap * (columns - 1)) / columns;
            return Wrap(
              spacing: gap,
              runSpacing: 12,
              children: [
                for (final (label, value) in facts)
                  SizedBox(width: width, child: _Fact(label, value)),
              ],
            );
          },
        ),
        Wrap(
          spacing: 16,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SegmentedButton<RunMode>(
              segments: [
                for (final option in RunMode.values)
                  ButtonSegment(value: option, label: Text(option.label)),
              ],
              selected: {mode},
              onSelectionChanged: busy || awaitingReview
                  ? null
                  : (selection) => onModeChanged(selection.first),
            ),
            FilledButton.icon(
              onPressed: busy || awaitingReview ? null : onRun,
              icon: const Icon(Icons.play_arrow),
              label: Text(busy ? 'Running…' : 'Run review'),
            ),
            if (awaitingReview)
              const Text(
                'Decide on the current review before starting another.',
              ),
          ],
        ),
      ],
    );
  }

  static String _words(String code) => code
      .replaceAll('_', ' ')
      .toLowerCase()
      .replaceFirst(RegExp(r'^id\b'), 'ID')
      .replaceFirst(RegExp(r'^pep$'), 'PEP');

  static String _describe(CaseDocument document) {
    final expiry = document.expiryDate;
    final state = !document.provided
        ? 'missing'
        : expiry == null
        ? 'provided'
        : 'expires $expiry';
    final name = _words(document.type);
    return '${name[0].toUpperCase()}${name.substring(1)}: $state';
  }
}

class _Fact extends StatelessWidget {
  const _Fact(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: theme.textTheme.labelMedium?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        Text(value),
      ],
    );
  }
}
