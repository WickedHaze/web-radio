FROM python:3.14-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV RADIO_HOST=0.0.0.0 \
    PORT=8000 \
    RADIO_DATA_DIR=/app/data
EXPOSE 8000
VOLUME ["/app/data"]

CMD ["waitress-serve", "--host=0.0.0.0", "--port=8000", "--threads=8", "wsgi:application"]
