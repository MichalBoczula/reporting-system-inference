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
