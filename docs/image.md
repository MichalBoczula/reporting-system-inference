# Build and release

CI tests the Python wheel, runs the CPU benchmark, and exercises the packaged HTTPS gateway. On main it publishes the tested gateway image to GHCR and records the image digest for Terraform. The VM also runs the private llama.cpp container pinned in ops/model.env. The README describes VM configuration and benchmark reproduction.
