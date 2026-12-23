## Why

The 1.9.1 engine refuses Apple7 and Apple8. The first useful outcome is a reproducible, isolated Qwen4 text session on a 64 GiB M1 Max, with no risk to the existing installation.

## What Changes

- Integrate the reviewed 1.9.1 Apple7/8 port including its two post-tag fixes into an independent candidate.
- Keep existing workflows, release configuration and proven binaries in place.
- Add portable behavior checks, a dedicated M1 Max pilot and local evidence of what actually ran.

## Capabilities

### New Capabilities

- `apple-silicon-inference` — family-specific dispatch and evidence for local Qwen4 inference.

## Impact

Metal kernels and ABI, model loading, scheduling, CLI and server options, tests, app preferences and documentation. No deployment, changes to installed clients or automatic fallback to a remote provider.
