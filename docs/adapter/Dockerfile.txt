FROM python:3.14-alpine

WORKDIR /app

COPY adapter.py /app/adapter.py

ENV PYTHONUNBUFFERED=1
ENV OLLAMA_URL=http://host.docker.internal:11434
ENV PROSAIC_ADAPTER_PORT=18473

EXPOSE 18473

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD python3 -c "import os,urllib.request; p=os.environ.get('PROSAIC_ADAPTER_PORT','18473'); urllib.request.urlopen('http://127.0.0.1:'+p+'/health', timeout=2).read()" || exit 1

CMD ["python3", "/app/adapter.py"]
