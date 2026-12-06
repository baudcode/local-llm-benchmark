"""Count the boxes of each class in the Indoor Object Detection Dataset zip."""

import collections
import json
import sys
import xml.etree.ElementTree as ET
import zipfile


def count_classes(zip_path: str) -> dict[str, int]:
    """Count the box labels in all annotation files.

    Args:
        zip_path: Path of the downloaded dataset zip.

    Returns:
        Class name to box count, largest class first.
    """
    counts: collections.Counter[str] = collections.Counter()
    with zipfile.ZipFile(zip_path) as archive:
        for name in sorted(n for n in archive.namelist() if n.endswith(".xml")):
            root = ET.fromstring(archive.read(name))
            counts.update(label.text.strip() for label in root.iter("label") if label.text)
    return dict(counts.most_common())


if __name__ == "__main__":
    print(json.dumps(count_classes(sys.argv[1]), indent=2))
