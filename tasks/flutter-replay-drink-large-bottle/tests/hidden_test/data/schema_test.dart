import 'package:flutter_test/flutter_test.dart';
import 'package:otterly/data/schema.dart';

void main() {
  test('schema contains the history and dedupe invariants', () {
    final sql = AppSchema.createStatements.join('\n').toLowerCase();
    expect(sql, contains('drink_name_at_log'));
    expect(sql, contains('hydration_factor_at_log'));
    expect(sql, contains('goal_ml_that_day'));
    expect(sql, contains('activity_level'));
    expect(sql, contains('log_day_key'));
    expect(
      sql,
      contains('create unique index if not exists idx_entries_dedupe'),
    );
    expect(sql, contains('where client_dedupe_key is not null'));
  });

  test('body details and setup draft are isolated rows', () {
    final sql = AppSchema.createStatements.join('\n').toLowerCase();
    expect(sql, contains('create table if not exists calculator_inputs'));
    expect(sql, contains('create table if not exists setup_draft'));
    expect(sql, contains('mascot_id'));
    expect(sql, contains('mascot_motion'));
  });
}
