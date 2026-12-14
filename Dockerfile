FROM python:3.13-slim

# Lambda Web Adapter: lets this normal web container run on AWS Lambda
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.1 /lambda-adapter /opt/extensions/lambda-adapter
ENV AWS_LWA_READINESS_CHECK_PATH=/health

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
RUN pip install .

RUN useradd --create-home --uid 1000 appuser
USER appuser

ENV PORT=8080
EXPOSE 8080

CMD exec uvicorn clausecheck.api.main:app --host 0.0.0.0 --port ${PORT}
