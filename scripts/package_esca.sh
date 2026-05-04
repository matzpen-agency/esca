#!/bin/bash

# Script to package Esca images and SDK for offline deployment
set -e

# Configuration
OUTPUT_DIR="dist/esca-package"
SDK_PATH="packages/esca-sdk"
SERVICES=("esca-broker" "esca-compute" "esca-console")

# Ensure images are built for amd64 architecture (standard for most Kubernetes/OpenShift clusters)
# This prevents "exec format error" when building on Apple Silicon (arm64)
export DOCKER_DEFAULT_PLATFORM=linux/amd64

echo "--- Starting Esca Packaging ---"

# 1. Create output directory
mkdir -p "$OUTPUT_DIR"
echo "Created output directory: $OUTPUT_DIR"

# 2. Build and Save Images
echo "--- Packaging Docker Images ---"
GIT_HASH=$(git rev-parse --short HEAD || echo "latest")
echo "Using tag: $GIT_HASH"

for service in "${SERVICES[@]}"; do
    base_image="esca-$service"
    tagged_image="$base_image:$GIT_HASH"
    
    echo "Building $service..."
    docker compose build "$service"
    
    echo "Tagging $base_image:latest as $tagged_image..."
    docker tag "$base_image:latest" "$tagged_image"
    
    echo "Saving $tagged_image to $OUTPUT_DIR/$service.tar..."
    docker save -o "$OUTPUT_DIR/$service.tar" "$tagged_image"
done

# 3. Build and Copy SDK
echo "--- Packaging SDK ---"
if [ -d "$SDK_PATH" ]; then
    echo "Building SDK..."
    uv build --package esca-sdk
    
    echo "Copying SDK dist to $OUTPUT_DIR/sdk..."
    mkdir -p "$OUTPUT_DIR/sdk"
    cp -r dist/esca_sdk* "$OUTPUT_DIR/sdk/"
else
    echo "Warning: SDK path $SDK_PATH not found, skipping SDK packaging."
fi

# 4. Final summary
echo "--- Packaging Complete ---"
echo "Contents of $OUTPUT_DIR:"
ls -lh "$OUTPUT_DIR"
echo "Done."
