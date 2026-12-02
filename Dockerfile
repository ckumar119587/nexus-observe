ARG PYTHON_IMAGE=python:3.11-slim
FROM ${PYTHON_IMAGE}
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 NEXUS_CONTAINER=1
COPY src ./src
COPY config ./config
COPY web ./web
RUN mkdir -p /app/data/generated && chown 10001:10001 /app/data/generated
USER 10001:10001
EXPOSE 8093
CMD ["python", "-B", "-m", "src.console"]
