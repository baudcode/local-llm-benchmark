# Class distribution of a detection dataset

Download the dataset and write the answer, yes or no, if this dataset has class distribution issues.

Download URL:

https://zenodo.org/api/records/2654485/files/Indoor%20Object%20Detection%20Dataset.zip/content

Alternate download URL: https://zenodo.org/records/2654485/files/Indoor%20Object%20Detection%20Dataset.zip?download=1

The download is 411 MB. Its MD5 checksum is `a6c008910749bc9392df6a3f049de29a`.
Large downloads may take several minutes. Allow at least 300 seconds for the download command (set `timeout_s` on the bash tool if available), and resume a partial download if interrupted.

## Rule

Count the annotated bounding boxes of each class in the full dataset (all annotation files together). The dataset has class distribution issues when the largest class has more than 10 times the boxes of the smallest class.

## What to deliver

Write the file `answer.json` in this folder, with these four keys:

```json
{
  "has_distribution_issues": true,
  "largest_class": "class_name",
  "smallest_class": "class_name2",
  "imbalance_ratio": 1.23
}
```

- `has_distribution_issues`: `true` for yes, `false` for no.
- `largest_class` and `smallest_class`: the class names, written exactly as the annotation files write them.
- `imbalance_ratio`: the box count of the largest class divided by the box count of the smallest class, rounded to two decimal places.

The values in the example are not the real values.
