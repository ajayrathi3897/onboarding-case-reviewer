import 'package:flutter/material.dart';

import '../models.dart';
import 'common.dart';

class CaseList extends StatelessWidget {
  const CaseList({
    super.key,
    required this.cases,
    required this.error,
    required this.selectedId,
    required this.onSelect,
    required this.onRetry,
  });

  final List<CaseSummary>? cases;
  final String? error;
  final String? selectedId;
  final ValueChanged<String> onSelect;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final items = cases;
    final message = error;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (message != null)
          Padding(
            padding: const EdgeInsets.all(12),
            child: ErrorMessage(text: message, onRetry: onRetry),
          ),
        if (items == null && message == null) const LoadingIndicator(),
        if (items != null && items.isEmpty)
          const EmptyMessage(
            icon: Icons.inbox_outlined,
            text: 'There are no cases yet. Use "Add case" to create one.',
          ),
        if (items != null)
          for (final item in items)
            ListTile(
              selected: item.id == selectedId,
              selectedTileColor: Theme.of(
                context,
              ).colorScheme.secondaryContainer.withValues(alpha: 0.5),
              title: Text(item.fullName),
              subtitle: Text(
                '${item.id}, ${item.customerType == 'BUSINESS' ? 'business' : 'individual'}',
              ),
              trailing: _statusTag(item),
              onTap: () => onSelect(item.id),
            ),
      ],
    );
  }

  /// An active run matters more to a reviewer than the stored case status.
  Widget _statusTag(CaseSummary item) => switch (item.latestRunStatus) {
    RunStatus.awaitingReview => Tag(
      RunStatus.awaitingReview.label,
      color: warningColor,
    ),
    RunStatus.running => Tag(RunStatus.running.label, color: neutralColor),
    _ => Tag(item.status.label, color: caseStatusColor(item.status)),
  };
}
