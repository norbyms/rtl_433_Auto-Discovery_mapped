ARG BUILD_FROM=ghcr.io/home-assistant/amd64-base-python:3.12-alpine3.21
FROM ${BUILD_FROM}

RUN pip install --no-cache-dir --prefer-binary paho-mqtt==1.6.1 PyYAML==6.0.3
COPY app/ /app/
COPY run.sh /run.sh
RUN chmod 0755 /run.sh

CMD ["/run.sh"]
