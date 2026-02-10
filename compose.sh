#!/bin/bash
docker compose -p siteintel --env-file .env -f docker/base.yml "$@"