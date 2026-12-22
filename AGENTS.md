# Benchmark workflow

Run the harness, Codex CLI, and graders on a macOS or Linux controller. Connect directly to llama.cpp on the controller or a trusted LAN.

For a running server, use `python3 -m llm_bench run rust-rgb-to-bgr --endpoint <base-url> --model-id <served-id> --context-tokens <size> --runs 1`. Codex needs a streaming `/v1/responses` endpoint and working model tool calls. Use `setup` only when you want to save the endpoint under a reusable model name. [Endpoint options](docs/cli.md#run)

To let the harness build and start llama.cpp on a Linux host over SSH, copy [hardware.example.toml](hardware.example.toml) to the Git-ignored `hardware.local.toml`. Set the host's LAN IP in `direct_host`, the SSH destination, and the backend. Omit `direct_host` to use an SSH tunnel. Keep shared model definitions and pinned builds in [models.toml](models.toml).

1. Follow the [controller setup](docs/cli.md#controller-setup) and use the native Codex executable. For managed models, follow the [SSH setup](docs/cli.md#run-the-catalog-on-your-hardware) and confirm key-based SSH with `ssh -o BatchMode=yes user@inference-host true`.
2. Verify the grader with `python3 -m llm_bench check rust-rgb-to-bgr`, then smoke-test with the endpoint command above or pass a configured model with `--model <alias>`.
3. Run `python3 -m llm_bench check all` before a new full-suite run, then use `run all` and `--runs 3` with the same model or endpoint options. Use `--agent builtin` for built-in agent comparisons. Reproduce a published result with its saved `--config`.

## Sharing benchmark results

Follow the [privacy checklist](docs/cli.md#sharing-results) before preparing reports. Use a GitHub noreply address for both author and committer. Run `python3 -m llm_bench.privacy origin/main..HEAD` before pushing and resolve findings in the original commits. Review all supporting files manually.
