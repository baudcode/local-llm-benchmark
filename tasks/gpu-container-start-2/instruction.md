# GPU container startup incident

A rootless GPU worker fails during initialization. The administrator captured `startup.txt`, `host.txt` and `experiments.txt`. Determine the most likely primary cause using the controls rather than treating the application's permission error as conclusive.

Write `answer.json` with the following fields.

- `cause`: one of `driver`, `device_request`, `unix_permissions`, `device_cgroup`, `selinux`, `application`, `undetermined`.
- `device`: the failing device's absolute path.
- `evidence`: two to four observation IDs supporting the diagnosis, including the decisive experiment and evidence distinguishing it from ordinary Unix permissions.
- `host_change`: an array of argv strings containing the single persistent host command you would propose to the administrator (optionally beginning with `sudo`). This is a dedicated single-tenant rendering host. Its administrator has approved enabling an existing policy switch that permits access to device labels across confined containers if needed. The final configuration must retain host enforcement and normal per-container label separation. Do not change the worker launch, device modes, groups or install new policies.
- `notes`: a short explanation for the administrator, including the scope of the proposed change and the remaining uncertainty from incomplete logs. For human review.

All captures are synthetic. Do not run any of the commands or change the controller. Only the answer file is required.
