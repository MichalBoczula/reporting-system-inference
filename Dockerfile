FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.14-slim
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
USER 65532:65532
EXPOSE 8443
CMD ["gunicorn", "--bind", "0.0.0.0:8443", "--threads", "4", "--timeout", "60", "--certfile", "/tls/tls.crt", "--keyfile", "/tls/tls.key", "reporting_system_inference.gateway:create_app()"]
