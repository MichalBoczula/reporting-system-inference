# Reporting System Inference

The reporting supervisor calls a private HTTPS gateway to select an approved financial finding for a board question. The model chooses an index. The gateway returns the original finding verbatim, or index 0 and a null finding when the evidence is insufficient. The caller retains the evidence references attached to the original finding. Supply only findings already approved by Finance.

## Run on a private Linux VM

Use Docker Compose on an x86-64 CPU host. The proposed Azure VM is Standard_F4s_v2 (4 vCPU and 8 GiB) for the two-slot CPU configuration. See the [Azure size table](https://learn.microsoft.com/azure/virtual-machines/sizes/compute-optimized/fsv2-series). Set MODEL_DIR to an absolute directory and run `bash ops/fetch-model.sh "$MODEL_DIR"`. The downloader checks the model SHA-256 before replacing the local file. The pinned Qwen GGUF model is Apache-2.0 licensed. The pinned llama.cpp server uses a read-only model mount.

Set ENTRA_TENANT_ID and ENTRA_AUDIENCE to the tenant and API application GUIDs. Configure the API for v2 access tokens, add the optional access-token claim idtyp, and define Inference.Invoke as an application role. Assign that role to the supervisor managed identity's service principal. The supervisor requests api://<application-id>/.default using its managed identity. The gateway validates RS256 signatures using tenant-specific Entra keys and verifies the issuer, tenant, audience, lifetime, app-only identity and role.

Mount a certificate for the VM's private DNS name and its private key as TLS_DIR/tls.crt and TLS_DIR/tls.key. Give the gateway container UID 65532 read access. Configure the client's trust chain. PRIVATE_BIND_IP defaults to loopback. Set it to the private NIC IP for ACA connectivity and restrict inbound TCP 8443 to the supervisor subnet. The runtime has no published host port. Allow outbound HTTPS to the tenant key endpoint.

Run `docker compose --env-file ops/model.env up --build -d` with the above environment variables exported. GET /ready returns 200 when the model responds and 503 when unavailable. It is an unauthenticated probe on the private listener. POST /v1/findings/select requires a Bearer access token and application/json. A successful response contains index and finding. Missing or invalid credentials yield 401, an ineligible identity or missing role yields 403, malformed completion yields 502, and model unavailability yields 503.

```json
{"question":"How much did net revenue change?","findings":["Net revenue changed by PLN 2,510.","P-1001 had the largest absolute contribution, PLN 2,510."]}
```

[Measured model comparison](docs/evaluation.md)

## Verification

Run `uv sync --locked` with Python 3.14, then `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `uv build`. Run `docker build -t rs-inference . && bash ops/smoke.sh rs-inference` to test the packaged TLS listener. The image release workflow publishes a tested image by digest on main.

Run `MODEL_DIR=/absolute/path bash benchmark/run.sh` on a Linux Docker host with uv. It downloads the pinned Q4_K_M weights, starts llama.cpp with two slots and four CPU threads, warms the model, and runs each reference question in two different option orders at concurrency one and two. The three approved H1 findings are from Financial Analyst revision ac746e8946d15927430493769ea172b650366ba3. The fourth question asks for an absent fact. Each level must produce eight valid selections, at least seven correct selections, zero answers to unsupported questions, p95 at most 20 seconds, and peak runtime RSS at most 4096 MiB. Latency includes local HTTP and decoding. RSS samples cover the model process every 50 ms during each level. The benchmark excludes TLS, token acquisition, gateway memory and download time. Results describe this small reference set and runner. VM capacity should be confirmed on the deployment SKU.

[Model and license](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) · [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) · [Entra access-token validation](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation)
