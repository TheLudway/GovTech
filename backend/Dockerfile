FROM python:3.12-slim

RUN pip install --no-cache-dir uv

WORKDIR /app

# Capa de dependencias por separado de la del código: cambiar solo src/ no reinstala nada.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project

COPY src ./src
COPY tests ./tests
RUN uv sync --frozen

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "govtech_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
