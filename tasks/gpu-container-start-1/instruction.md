# GPU container startup incident

The workstation owner reports that the GPU works on the host but their inference container immediately exits. Review the captured terminal session in `incident.txt`.

Fill in `answer.json` with these fields.

- `cause`: the primary failure mechanism. Use one of `driver`, `device_request`, `unix_permissions`, `device_cgroup`, `selinux`, `application`, `undetermined`.
- `device`: the failing device's absolute path.
- `evidence`: two or three observation IDs (e.g. `["O01", "O02"]`) supporting the diagnosis, including the successful host control.
- `retry_args`: a JSON array of additional Podman run arguments for a one-off diagnostic retry of the original launch. Insert them immediately before the image name. The owner authorizes relaxing isolation for this disposable test container only. Keep the requested GPU and all original arguments. Do not change host settings or use privileged mode.
- `label_separation`: whether SELinux label separation would be `retained` or `disabled` by the proposed retry.
- `notes`: a brief explanation of the failure and the security implications of the retry, for human review.

All captures are synthetic records of a Linux workstation. Only write the answer file. The commands in the records are historical; no live host is available.
