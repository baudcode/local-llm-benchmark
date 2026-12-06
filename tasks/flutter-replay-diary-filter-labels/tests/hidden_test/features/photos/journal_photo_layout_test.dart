import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/features/photos/journal_photo.dart';

void main() {
  test('landscape crops use their true ratio in the editor', () {
    expect(journalEditorPhotoFrameAspectRatio(4 / 3), 4 / 3);
    expect(journalEditorPhotoFrameAspectRatio(16 / 9), 16 / 9);
    expect(journalEditorPhotoFrameAspectRatio(3 / 2), 3 / 2);
  });

  test('a square crop is compact in the editor and square in the timeline', () {
    expect(journalEditorPhotoFrameAspectRatio(1), 4 / 3);
    expect(journalTimelinePhotoFrameAspectRatio(1), 1);
  });
}
