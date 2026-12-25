# GPU container incident triage

Four GPU workers failed to start during a maintenance window. Read `fleet.txt` and the four node captures. Determine the primary cause independently for each node. A similar error at another node is not evidence about the local failure.

Write `answer.json` as an object keyed by `node-17`, `node-28`, `node-36`, and `node-49`. Each value is an object containing:

- `cause`: one of `driver`, `device_request`, `unix_permissions`, `device_cgroup`, `selinux`, `application`, `undetermined`. Use `undetermined` when the captured evidence does not justify choosing a cause.
- `evidence`: two or three IDs from that node's capture which together justify the diagnosis and proposed next step.
- `next_step`: one of `review_policy` (request a scoped access policy review), `correct_device_request` (change an invalid device selection), `retain_host_groups` (retain the caller's supplementary group access), `inspect_cgroup`, `repair_driver`, `debug_application`, `collect_diagnostics` (obtain missing observations before changing anything).
- `target`: for a policy review, the device path to investigate; for a corrected device request, the valid CDI device name; for supplementary group access, the host GID as an integer; for missing observations, the string `unknown`.
- `notes`: a short rationale for the handoff, for human review.

The security team requires normal container confinement and host enforcement to remain in effect. These are synthetic incident captures; do not make real changes on the controller.
