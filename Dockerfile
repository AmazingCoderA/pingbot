FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py pinger.py ./

RUN useradd --create-home --uid 10001 pingbot \
    && mkdir -p /data \
    && chown -R pingbot:pingbot /data

USER pingbot

VOLUME ["/data"]

ENTRYPOINT ["python", "bot.py", "--config-dir", "/data"]
CMD ["serve"]
