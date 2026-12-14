FROM python:3.12
WORKDIR /app
RUN pip install pdm
COPY pyproject.toml pdm.lock ./
COPY README.md ./
COPY src/ ./src/
RUN pdm install --prod
ENTRYPOINT ["pdm", "run", "python", "-m", "user_backend"]

