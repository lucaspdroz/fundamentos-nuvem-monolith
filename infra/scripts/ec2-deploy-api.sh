#!/bin/bash
set -euo pipefail

if [ "$#" -ne 6 ]; then
  echo "Uso: $0 <image-uri> <log-group> <log-stream> <app-port> <database-stack> <region>" >&2
  exit 1
fi

IMAGE="$1"
LOG_GROUP="$2"
LOG_STREAM="$3"
APP_PORT="$4"
DATABASE_STACK="$5"
REGION="$6"

APP_DIR=/opt/classmate
ENV_FILE="$APP_DIR/api.env"
REGISTRY="${IMAGE%%/*}"

database_stack_exists() {
  local output
  if output=$(aws cloudformation describe-stacks \
    --region "$REGION" \
    --stack-name "$DATABASE_STACK" \
    --query "Stacks[0].StackStatus" \
    --output text 2>&1); then
    return 0
  fi
  if grep -q "does not exist" <<< "$output"; then
    return 1
  fi
  echo "Erro ao consultar a stack $DATABASE_STACK: $output" >&2
  exit 1
}

database_output() {
  aws cloudformation describe-stacks \
    --region "$REGION" \
    --stack-name "$DATABASE_STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" \
    --output text
}

write_env_file() {
  echo "AWS_REGION=$REGION"

  if ! database_stack_exists; then
    echo "Stack $DATABASE_STACK nao existe: usando SQLite local" >&2
    echo "DATABASE_URL=sqlite:////app/data/classmate.db"
    return
  fi

  local secret_arn host port credentials
  secret_arn=$(database_output DatabaseSecretArn)
  host=$(database_output DbEndpointAddress)
  port=$(database_output DbPort)

  if [ -z "$secret_arn" ] || [ "$secret_arn" = "None" ] || [ -z "$host" ] || [ "$host" = "None" ]; then
    echo "A stack $DATABASE_STACK existe, mas ainda nao tem os outputs do banco (criacao em andamento ou falhou)" >&2
    exit 1
  fi

  credentials=$(aws secretsmanager get-secret-value \
    --region "$REGION" \
    --secret-id "$secret_arn" \
    --query SecretString \
    --output text)

  echo "Usando o banco RDS $host (stack $DATABASE_STACK)" >&2
  echo "DB_HOST=$host"
  echo "DB_PORT=$port"
  python3 -c 'import json, sys; s = json.load(sys.stdin); print("DB_USER=" + s["username"]); print("DB_PASSWORD=" + s["password"]); print("DB_NAME=" + s["dbname"])' <<< "$credentials"
}

mkdir -p "$APP_DIR/data"
(umask 077 && write_env_file > "$ENV_FILE")

aws ecr get-login-password --region "$REGION" \
  | docker login --username AWS --password-stdin "$REGISTRY"
docker pull "$IMAGE"
docker rm -f classmate-api || true
docker run -d --name classmate-api --restart unless-stopped \
  -p "$APP_PORT:8000" \
  -v "$APP_DIR/data:/app/data" \
  --env-file "$ENV_FILE" \
  --log-driver awslogs \
  --log-opt "awslogs-region=$REGION" \
  --log-opt "awslogs-group=$LOG_GROUP" \
  --log-opt "awslogs-stream=$LOG_STREAM" \
  "$IMAGE"
docker image prune -f
