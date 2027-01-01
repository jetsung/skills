FROM python:3.13-slim
LABEL maintainer="Jetsung Chan <i@jetsung.com>"

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

ENTRYPOINT ["myapp"]
