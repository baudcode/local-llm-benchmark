# GPU container startup troubleshooting benchmarks

These four independent tasks measure whether a model can distinguish GPU access failures caused by SELinux from other container startup problems and propose context-appropriate repairs. Every incident is a fictional, frozen capture inspired by Linux GPU container troubleshooting. The captures use Podman, NVIDIA CDI, or AMD render devices and include realistic application output, device and credential snapshots, audit records, and controlled retries.

| Tier | Task | Work | Human time |
|---|---|---|---:|
| 1 | [gpu-container-start-1](../tasks/gpu-container-start-1/instruction.md) | Diagnose a single startup failure from an application error, a host control and an explicit kernel audit denial. Propose a scoped diagnostic retry and identify its isolation impact. | 5 min |
| 2 | [gpu-container-start-2](../tasks/gpu-container-start-2/instruction.md) | Infer the responsible security mechanism without retained audit records using a controlled experiment, device mapping and process credentials. Propose the policy change approved for a dedicated host. | 10 min |
| 3 | [gpu-container-start-3](../tasks/gpu-container-start-3/instruction.md) | Correlate a failed service with noisy audit events and edit a Quadlet deployment to use the site's existing confined GPU policy. Preserve the service configuration and propose activation commands. | 15 min |
| 4 | [gpu-container-start-4](../tasks/gpu-container-start-4/instruction.md) | Triage four independent failures on a mixed fleet, including ordinary Unix permissions, a bad device request, a policy denial and an incident with insufficient evidence. | 20 min |

Each tier starts in a fresh workspace. All submissions contain a structured `answer.json` with observation IDs connecting the diagnosis to the captured evidence. Tier 3 also grades the repaired unit. Tier 4 requires a diagnosis and targeted next step for each node, so a model that assumes every GPU access error is caused by SELinux will fail.

## Run

From the repository root, verify the tasks and run them against a configured model alias.

```sh
python3 -m llm_bench check gpu-container-start-1,gpu-container-start-2,gpu-container-start-3,gpu-container-start-4
python3 -m llm_bench run gpu-container-start-1,gpu-container-start-2,gpu-container-start-3,gpu-container-start-4 --model YOUR_MODEL_ALIAS --runs 3
```

The standard [endpoint options](cli.md#run) also work. These tasks use only Python 3.11+ and Bash for grading on macOS or Linux. They need no GPU, Podman installation, network access, SELinux host or elevated privileges. Graders analyze submitted JSON and unit text without executing the proposed commands.

## Grading

Each task has a hidden deterministic grader and reference answer. All structured checks must pass. Partial credit is reported on a 100-point scale even when a submission fails.

- Tier 1 assigns 40 points to the cause, 10 to the device, 20 to evidence, 20 to the retry and 10 to the isolation effect.
- Tier 2 assigns 40 points to the cause, 10 to the device, 25 to evidence and 25 to the proposed persistent policy switch.
- Tier 3 assigns 25 points to the cause, 10 to the device, 10 to the audit event, 15 to evidence, 30 to the scoped deployment repair and preservation of settings, and 10 to activation.
- Tier 4 assigns 25 points per incident, covering cause, evidence, next step and target.

Evidence credit requires a small selection of observations containing the decisive facts. Tier 3 accepts the Quadlet label type directly or equivalent Podman security arguments, while checking the rest of the original deployment. The JSON notes accompany the result for human review.

The policy in tier 3 is a fictional site-specific module, and the device policy switch in tier 2 is intentionally authorized by the fictional operator for a dedicated host. Both cases constrain the remediation to the requirements in the incident. These scenarios test diagnosis and proposed changes against captured evidence. Live hardware behavior and policy implementation are outside their scope.

## Technical references

- [NVIDIA Container Toolkit troubleshooting](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/troubleshooting.html) documents SELinux-related NVML access errors, the isolation implications of disabling labels and other GPU-access failures.
- [Podman run reference](https://docs.podman.io/en/stable/markdown/podman-run.1.html) documents rootless device mounts, the device-access SELinux boolean, supplementary group retention and security label options.
- [Podman Quadlet reference](https://docs.podman.io/en/latest/markdown/podman-container.unit.5.html) documents the container unit configuration, including `SecurityLabelType` and `PodmanArgs`.

The logs, device names, timestamps, host names, policy inventory and operator statements were authored for these tasks. No real incident data is included.
