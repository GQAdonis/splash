## Context

Base GQAdonis/splash 4250b8664936b2cfb21d556bea517c9dfe1961a8.
Community release paperniuk/splash 4d7c15be9d0fbc944912f175c8495c55a001997d.
The existing m1-1.9.1 tip 15d9a09ea8836f4593d36da45dfcd3e0ca27ad5c contains that release and the engine changes through 8f16763dc3132197ef78996775fc096e8059a009, including the Muse ANE fix and GGUF MMA tuning. Use the tip's runtime and supporting tests together. Release benchmarks do not qualify this revision.

## Goals / Non-Goals

Qualify the text-only UD-Q4_K_M GGUF and matching DFlash2 draft first. Exclude production rollout, system tuning, vision, adapters and NVFP4 KV from the first acceptance claim.

## Decisions

Use one class for Apple7/8 with distinct MoE thresholds. Retain the other device and OS checks. Use register MMA, FP32 tables, precise rotary functions, coherent split reductions and per-pipeline capacity limits. Keep host selection, function constants, scratch layouts and shader names synchronized. Pin the port by source object. Retain the fork's own automation and notices. Omit unrelated fundraising, star tracking and community CI.

## Risks / Trade-offs

Shader instrumentation may skip MPP cases. Inspect every skip and require an uninstrumented numerical check before acceptance. A portable selection test says nothing about compiled shader residency. The first target is a Mac with 24 or 32 GPU cores and sufficient free disk. Never treat another Apple family as an M1 receipt. Compare M2 and M4 separately.

## Migration Plan

Use a fresh checkout and unique data, cache and build paths. Record target and draft revisions, device, source and toolchain. Use a single bounded first attempt. Retain failures before any repair. Keep main and both prior M1 branches unchanged. Rollback consists of stopping only the candidate and retaining the prior executable and configuration. No OpenSpec archive before hardware review.
