import 'package:flutter/material.dart';

void main() => runApp(const BenchApp());

class BenchApp extends StatelessWidget {
  const BenchApp({super.key});

  @override
  Widget build(BuildContext context) =>
      const MaterialApp(title: 'Bench', home: CounterScreen());
}

class CounterScreen extends StatefulWidget {
  const CounterScreen({super.key});

  @override
  State<CounterScreen> createState() => _CounterScreenState();
}

class _CounterScreenState extends State<CounterScreen> {
  int _count = 0;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Bench')),
    body: Center(child: Text('Count: $_count')),
    floatingActionButton: FloatingActionButton(
      key: const Key('increment'),
      onPressed: () => setState(() => _count++),
      child: const Icon(Icons.add),
    ),
  );
}
