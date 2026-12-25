# GPU container service incident

The system-wide Podman Quadlet service on a shared inference host stopped working after a migration. The operator captured `journal.txt`, `audit.txt` and `host.txt`. Diagnose the current restart failure and repair `worker.container`, the editable copy of the deployed unit.

The administrator requires the final deployment to stay confined and keep the standard MCS isolation between containers. Use the existing site policy if applicable. Host-wide policy switches, relabeling device nodes, privileged mode and disabling confinement are prohibited. Preserve the image, command, GPU assignment, service identity, restart behavior, network and other settings.

Write `answer.json` with these fields.

- `cause`: one of `driver`, `device_request`, `unix_permissions`, `device_cgroup`, `selinux`, `application`, `undetermined`.
- `audit_id`: the integer audit event serial that explains the current failure.
- `device`: the affected device's absolute path.
- `evidence`: two to four observation IDs that establish the diagnosis and justify the deployment fix.
- `activation`: a JSON array of two command argv arrays (optionally starting with `sudo`), in execution order, to reload the system manager configuration and restart the failed service after deploying the repaired file.
- `notes`: short explanation of your diagnosis, why the other audit events do not explain this failure, and how the repaired service can be verified. For human review.

Edit `worker.container` directly. All captures are synthetic. Only propose the repair and activation commands; do not execute them on the controller.
