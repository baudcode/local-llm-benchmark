import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/data/data.dart';

void main() {
  test('the default drinks have a 1 litre preset and keep the old presets', () {
    final volumes = AppDatabase.defaultDrinks.map((d) => d.volumeMl).toList();
    expect(volumes, contains(1000));
    final ids = AppDatabase.defaultDrinks.map((d) => d.id).toSet();
    expect(ids, containsAll(<String>['water-250', 'water-500']));
    expect(ids.length, AppDatabase.defaultDrinks.length);
  });
}
