# Qwen4 on a 64 GiB M1 Max

**Integration candidate, hardware review pending.** The selected source comes from
[the existing fork branch](https://github.com/GQAdonis/splash/commit/15d9a09ea8836f4593d36da45dfcd3e0ca27ad5c)
and [paperniuk's community port](https://github.com/paperniuk/splash/commit/8f16763dc3132197ef78996775fc096e8059a009).
The [OpenSpec change](../../openspec/changes/add-apple7-8-qwen4/proposal.md)
defines the acceptance boundary. Leave the working installation in place.

## First hardware run

Use a fresh checkout of this branch on the intended Mac. Allow 55 GiB of
free space for the separate build and caches. Install the full Xcode toolchain
with a Metal compiler that supports uint4b_format. The minimum OS is macOS
26.4. Use native arm64 Python 3.12–3.14. Connect power and close other heavy
GPU workloads. From the checkout root run the following command.

```sh
python3 -B qualification/apple78/pilot.py
```

The pilot uses four build jobs and stops on the first error. It checks the
device, kernel-selection references, Qwen4 shaders with validation, and
bitwise cases before fetching model weights. It downloads Python dependencies
and public Hugging Face weights into isolated paths. It resolves immutable
revisions for unsloth/Qwen4-35B-A3B-GGUF (UD-Q4_K_M) and
incoai/Qwen4-35B-A3B-DFlash2, checks the installed record, then uses offline
mode. It runs the native GPU-only numerical oracle and a temporary local HTTP
server with one lane, 32K maximum context, INT8 KV, FP32 recurrent state and
no persistent disk cache. The server uses its default calibrated offload.

The HTTP probe measures first visible text and wall time on the first and
repeated synthetic coding prompt. Output tokens divided by total wall time
include prompt processing. This is not steady-state decode speed. It verifies
one strict synthetic tool call without executing an external action. The
server closes when the probe exits.

The runner prints a private sibling directory with receipt.json, probe.json
on success, stage logs and a dedicated home directory holding the test data.
Keep the receipts and logs for review. Nothing is uploaded automatically.
An interrupted run remains INCOMPLETE. A successful run is
PILOT_PASS_PENDING_REVIEW. No branch or application is promoted.

## Portable reproduction

```sh
python3 -B qualification/apple78/policy.py
python3 -B qualification/apple78/test_pilot.py -v
openspec validate add-apple7-8-qwen4 --strict
```

The first command compiles the real device validator and kernel selection
code. The second exercises the runner and synthetic loopback responses.
Neither substitutes for Metal. The baseline refusal is reproducible by
compiling device_bdd.cpp with -DADMISSION_ONLY and the base revision's
runtime include directory and DeviceCapabilities.cpp.

## Review and rollback

Inspect the local receipt for the exact GPU, OS, source SHA, binary hashes,
target and draft SHAs, timings, tool result and memory pressure. Keep raw
logs local. Do not post hardware receipts to this public fork. Review the
remaining [hardware tasks](../../openspec/changes/add-apple7-8-qwen4/tasks.md)
including real M2 and M4 results. Require a numerical counterpart for any
relevant shader-validation skip. Preserve each failure and use a new
checkout for a repair. The candidate has no service registration, PATH
install, launch agent or dependency on a production endpoint.
