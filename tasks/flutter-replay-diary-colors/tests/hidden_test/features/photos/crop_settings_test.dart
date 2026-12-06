import 'package:flutter_test/flutter_test.dart';
import 'package:photo_journal/features/photos/crop_settings.dart';

void main() {
  test('defaults to a 4:3 crop', () {
    final settings = CropSettings.defaults();

    expect(settings.ratio, CropRatio.ratio4x3);
    expect(settings.ratioX, 4);
    expect(settings.ratioY, 3);
  });

  test('uses conventional dimensions for every offered ratio', () {
    for (final ratio in CropRatio.values) {
      final settings = CropSettings(ratio: ratio);

      expect(settings.ratioX, ratio.landscapeX);
      expect(settings.ratioY, ratio.landscapeY);
    }
  });

  test('portrait crops swap dimensions and labels for every ratio', () {
    for (final ratio in CropRatio.values) {
      final settings = CropSettings(ratio: ratio, isPortrait: true);

      expect(settings.ratioX, ratio.landscapeY);
      expect(settings.ratioY, ratio.landscapeX);
      expect(settings.labelFor(ratio), '${settings.ratioX}:${settings.ratioY}');
    }
  });
}
