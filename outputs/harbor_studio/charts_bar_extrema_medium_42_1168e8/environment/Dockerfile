FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
RUN git clone https://github.com/pallets/click.git /workspace/click && \
    cd /workspace/click && git checkout 8b19813f2bfca99f1018a587a8cf54fc959f2e5d && \
    pip install --no-cache-dir -e . pytest pillow numpy

COPY stimulus.png /task/stimulus.png
WORKDIR /workspace
