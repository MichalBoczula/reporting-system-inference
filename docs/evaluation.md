# Inference evaluation

The H1 fixture contains three approved findings. Each run asks four questions in two different option orders at both concurrency levels. One question has no supporting evidence. The accuracy gate is 7/8 per level, with two correct abstentions, all responses structurally valid, p95 at most 20 seconds, and peak model-process RSS at most 4096 MiB.

| Model and configuration | Concurrent requests | Valid | Correct | Unsupported answers | p95 seconds | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Qwen2.5 0.5B, initial prompt | 1 | 8/8 | 2/8 | 0 | 0.408 | 708.8 |
| Qwen2.5 0.5B, initial prompt | 2 | 8/8 | 2/8 | 0 | 0.816 | 709.8 |
| Qwen2.5 1.5B, example-guided prompt | 1 | 8/8 | 5/8 | 0 | 1.384 | 1997.1 |
| Qwen2.5 1.5B, example-guided prompt | 2 | 8/8 | 5/8 | 0 | 4.711 | 2018.0 |
| Qwen3 4B, default weight repacking | 1 | 8/8 | 8/8 | 0 | 3.791 | 4747.7 |
| Qwen3 4B, default weight repacking | 2 | 8/8 | 8/8 | 0 | 13.470 | 4846.5 |
| Qwen3 4B, repacking disabled, microbatch 64 | 1 | 8/8 | 8/8 | 0 | 3.533 | 3050.9 |
| Qwen3 4B, repacking disabled, microbatch 64 | 2 | 8/8 | 8/8 | 0 | 13.693 | 3053.1 |

## Selection

Use Qwen3-4B-Instruct-2507 Q4_K_M with llama.cpp, two slots, four threads, a shared context of 4096 tokens, logical batch 128, microbatch 64 and weight repacking disabled. The 0.5B model abstained on all inputs. The 1.5B model missed relevant findings and was sensitive to their order. The first 4B configuration met the quality target and exceeded the memory budget. The selected configuration passed the accuracy, output validity, abstention, latency and memory gates.

These measurements came from four-vCPU x86-64 GitHub runners. RSS is the sampled resident memory of the llama-server process during warmed requests. The eight requests at each concurrency level cover four questions and two orderings. The p95 is the slowest sample at this sample size. Accuracy here measures selection of approved text. Broader financial analysis, cold starts, end-to-end TLS latency and Azure VM performance require separate measurements.

[0.5B run](https://github.com/MichalBoczula/reporting-system-inference/actions/runs/47119068770) · [1.5B run](https://github.com/MichalBoczula/reporting-system-inference/actions/runs/47119433915) · [4B initial run](https://github.com/MichalBoczula/reporting-system-inference/actions/runs/47119792863) · [4B accepted run](https://github.com/MichalBoczula/reporting-system-inference/actions/runs/47120303410)
