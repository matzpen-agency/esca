#!/bin/bash

# Script to package Esca images and SDK for offline deployment
set -e

# Configuration
OUTPUT_DIR="dist/esca-package"
SDK_PATH="packages/esca-sdk"
SERVICES=("esca-broker" "esca-compute" "esca-console")

echo "--- Starting Esca Packaging ---"

# 1. Create output directory
mkdir -p "$OUTPUT_DIR"
echo "Created output directory: $OUTPUT_DIR"

# 2. Build and Save Images
echo "--- Packaging Docker Images ---"
for service in "${SERVICES[@]}"; do
    image_name="esca-$service"
    echo "Building $service..."
    docker compose build "$service"
    
    echo "Saving $image_name to $OUTPUT_DIR/$service.tar..."
    docker save -o "$OUTPUT_DIR/$service.tar" "$image_name"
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
