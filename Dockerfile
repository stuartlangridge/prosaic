FROM python:3.14-alpine

RUN apk add --no-cache docker-cli

RUN python3 -m pip install --no-cache-dir 'PyYAML>=6.0.2,<7'

WORKDIR /app

COPY prosaic/ /app/prosaic/
COPY phase0.py /app/phase0.py

ENV PYTHONPATH=/app

ENTRYPOINT ["python3", "-m", "prosaic"]
