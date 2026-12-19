# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
WORKDIR /app
RUN pip install --no-cache-dir uv==0.12.23
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project --python /usr/local/bin/python
# No hosted controllers, OIDC, production agent, data or runtime secrets.
COPY src/yemen_customer_service/__init__.py ./src/yemen_customer_service/__init__.py
COPY src/yemen_customer_service/public_demo ./src/yemen_customer_service/public_demo
COPY src/yemen_customer_service/storage ./src/yemen_customer_service/storage
COPY src/yemen_customer_service/tool_server/__init__.py ./src/yemen_customer_service/tool_server/__init__.py
COPY src/yemen_customer_service/tool_server/models.py ./src/yemen_customer_service/tool_server/models.py
COPY src/yemen_customer_service/tool_server/client.py ./src/yemen_customer_service/tool_server/client.py
RUN uv sync --frozen --no-dev --python /usr/local/bin/python
RUN chmod -R a+rX /app && groupadd -g 10001 demo && useradd -u 10001 -g demo -m demo
# No runtime disk or root bootstrap. Durable counters live in Supabase Free.
USER 10001:10001
ENV HOME=/home/demo
EXPOSE 10000
ENTRYPOINT ["/app/.venv/bin/python", "-m", "yemen_customer_service.public_demo.launch"]
