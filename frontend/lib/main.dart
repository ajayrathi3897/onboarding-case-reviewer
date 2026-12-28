import 'package:flutter/material.dart';

import 'api.dart';
import 'review_screen.dart';

void main() => runApp(ReviewApp(api: Api()));

class ReviewApp extends StatelessWidget {
  const ReviewApp({super.key, required this.api});

  final Api api;

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Onboarding case reviewer',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F4E79)),
      useMaterial3: true,
    ),
    home: ReviewScreen(api: api),
  );
}
