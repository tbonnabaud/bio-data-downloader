#!/bin/bash

# Build the Docker image
docker build -t bio-data-downloader . && \
# Run the container
docker run -p 8080:80 bio-data-downloader