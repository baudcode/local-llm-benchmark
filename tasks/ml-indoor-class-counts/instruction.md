# Class statistics of a detection dataset

Create a statistical analysis about all classes and their counts inside this dataset:

https://zenodo.org/api/records/2654485/files/Indoor%20Object%20Detection%20Dataset.zip/content

Alternate download URL: https://zenodo.org/records/2654485/files/Indoor%20Object%20Detection%20Dataset.zip?download=1

The download is 411 MB. Its MD5 checksum is `a6c008910749bc9392df6a3f049de29a`.
Large downloads may take several minutes. Allow at least 300 seconds for the download command (set `timeout_s` on the bash tool if available), and resume a partial download if interrupted.

## What to deliver

Write the file `result.json` in this folder. It holds one JSON object. Each key is a class name, written exactly as the annotation files write it. Each value is the number of annotated bounding boxes of that class in the full dataset (all annotation files together), as an integer.

Format example (not the real names or numbers):

```json
{"class_name": 100, "class_name2": 102}
```

Include each class that has one box or more. Do not include other keys.
