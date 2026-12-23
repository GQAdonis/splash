# Portable verification · December 23, 2026

| Check | Observed result |
|---|---|
| Base 4250b866, synthetic Apple7 device at macOS 26.4 | Refused with apple_gpu_family_9_required as expected |
| Integration 8fedd809 against source 15d9a09e | 1,172 source and supporting blobs matched by object ID and mode, excluding .github and the README |
| Linux x86_64, GCC 14, C++20 | Passed 40 device/core profiles, 7,800 decisions and seven failure conditions |
| Reference rows | All 8,417 original rows preserved after filtering Apple7 and Apple8, plus 3,544 new rows |
| Local runner tests | Seven tests passed including synthetic loopback streaming, invalid tool calls, timeout, validation skip and changed reference rejection |
| OpenSpec 2.4.2 | Strict change validation passed |
| M1 Max hardware pilot | INCOMPLETE on Linux. Host check refused before build or weight download. No real-device timings |
| M2, M4, full native suite, release | Pending |

The original reference comparison covers stored expected values. The hardware
runner regenerates selection behavior with the compiled native test.
