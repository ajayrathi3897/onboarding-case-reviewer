import 'package:flutter/material.dart';

import '../api.dart';
import 'common.dart';

/// Closes with the id of the new case, or null when cancelled.
class AddCaseDialog extends StatefulWidget {
  const AddCaseDialog({super.key, required this.api});

  final Api api;

  @override
  State<AddCaseDialog> createState() => _AddCaseDialogState();
}

class _AddCaseDialogState extends State<AddCaseDialog> {
  final _json = TextEditingController();
  String? _error;
  bool _saving = false;

  @override
  void dispose() {
    _json.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final id = await widget.api.createCase(_json.text);
      if (mounted) Navigator.pop(context, id);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = error.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final error = _error;
    return AlertDialog(
      title: const Text('Add case'),
      content: SizedBox(
        width: 560,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: 12,
            children: [
              const Text(
                'Paste a case as JSON, using the format of the files in the '
                'samples folder. Use synthetic data only.',
              ),
              TextField(
                controller: _json,
                enabled: !_saving,
                minLines: 8,
                maxLines: 14,
                style: const TextStyle(fontFamily: 'monospace', fontSize: 13),
                decoration: const InputDecoration(
                  labelText: 'Case JSON',
                  alignLabelWithHint: true,
                  border: OutlineInputBorder(),
                ),
              ),
              if (error != null) ErrorMessage(text: error),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _saving ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _saving ? null : _save,
          child: const Text('Add case'),
        ),
      ],
    );
  }
}
