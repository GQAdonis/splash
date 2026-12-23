## ADDED Requirements

### Requirement: Hardware admission and isolation
The runtime SHALL admit Apple7 and Apple8 with the 1.9.1 system limits and retain the device policy for newer GPUs.

#### Scenario: Older Mac passes the common limits
- **GIVEN** a family 7 or 8 device with unified memory, a valid budget, 32 KiB threadgroup memory, 1024 threads and macOS 26.4
- **WHEN** the runtime validates and plans work
- **THEN** it selects the register MMA policy and matching repack and expert-load functions

#### Scenario: Unsupported capabilities fail closed
- **WHEN** a family below 7, an old OS, an invalid working set, a narrow threadgroup or missing unified memory is presented
- **THEN** admission fails before loading weights

#### Scenario: Newer GPU policy remains intact
- **WHEN** families 9, 10 and 11 are planned
- **THEN** they retain their original classes, dispatch tables and reference rows

### Requirement: Qwen4 projection boundaries
The planner SHALL split only eligible register decode work at the Apple7/8 boundary.

#### Scenario: Eligible decode tile
- **WHEN** a register-capable decode workload has between 33 and 56 rows inclusive on Apple7 or Apple8
- **THEN** the first plan has 32 rows and the rest run in a second plan

#### Scenario: Other plans stay single
- **WHEN** the request is prefill, is outside that interval, uses an incompatible format or targets Apple9+
- **THEN** the Apple7/8 second decode pass is absent

### Requirement: Evidence for each physical machine
The first pilot SHALL run locally on a 64 GiB M1 Max and distinguish incomplete work from acceptance.

#### Scenario: Wrong host or insufficient resources
- **WHEN** the host fails an identity, capacity or toolchain check
- **THEN** the pilot stops before downloading weights and never substitutes a hosted GPU

#### Scenario: Bounded first model run
- **GIVEN** the approved host, isolated storage and recorded model revisions
- **WHEN** Qwen4-35B-A3B runs with INT8 KV and FP32 state
- **THEN** require the numerical oracle, nonempty generated output and structured tool response over loopback, with timing recorded separately from loading
- **AND** preserve logs on error and keep hardware acceptance pending until reviewed

#### Scenario: Release boundary
- **WHEN** a smoke run passes
- **THEN** M2, M4 regression, longer contexts, cancellation, concurrency and thermal tests remain separate review gates and no build is promoted
