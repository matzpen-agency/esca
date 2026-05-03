#!/bin/bash
set -e

CERTS_DIR="certs"
mkdir -p "$CERTS_DIR"

# Generate Root CA
openssl req -x509 -newkey rsa:4096 -keyout "$CERTS_DIR/ca.key" -out "$CERTS_DIR/ca.crt" -days 365 -nodes -subj "/CN=esca-root-ca"

# Generate Postgres Cert
openssl req -newkey rsa:2048 -nodes -keyout "$CERTS_DIR/postgres.key" -out "$CERTS_DIR/postgres.req" -subj "/CN=postgres"
openssl x509 -req -in "$CERTS_DIR/postgres.req" -CA "$CERTS_DIR/ca.crt" -CAkey "$CERTS_DIR/ca.key" -CAcreateserial -out "$CERTS_DIR/postgres.crt" -days 365

# Generate Mongo Cert
openssl req -newkey rsa:2048 -nodes -keyout "$CERTS_DIR/mongo.key" -out "$CERTS_DIR/mongo.req" -subj "/CN=mongodb"
openssl x509 -req -in "$CERTS_DIR/mongo.req" -CA "$CERTS_DIR/ca.crt" -CAkey "$CERTS_DIR/ca.key" -CAcreateserial -out "$CERTS_DIR/mongo.crt" -days 365
cat "$CERTS_DIR/mongo.crt" "$CERTS_DIR/mongo.key" > "$CERTS_DIR/mongo.pem"

# Generate Redis Cert
openssl req -newkey rsa:2048 -nodes -keyout "$CERTS_DIR/redis.key" -out "$CERTS_DIR/redis.req" -subj "/CN=redis"
openssl x509 -req -in "$CERTS_DIR/redis.req" -CA "$CERTS_DIR/ca.crt" -CAkey "$CERTS_DIR/ca.key" -CAcreateserial -out "$CERTS_DIR/redis.crt" -days 365

# Fix permissions
chmod 600 "$CERTS_DIR"/*.key
chmod 600 "$CERTS_DIR"/*.pem

echo "Certificates generated in ./$CERTS_DIR"
