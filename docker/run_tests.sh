#!/usr/bin/env bash
# Construye la imagen y corre todas las pruebas en Docker.
# Uso: ./docker/run_tests.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
docker build -t lubricentro-test -f "$REPO_ROOT/docker/Dockerfile" "$REPO_ROOT"
docker run --rm lubricentro-test
