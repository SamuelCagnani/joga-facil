#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p secrets

if [ ! -f secrets/jwt_secret.txt ]; then
  python3 -c "import secrets; open('secrets/jwt_secret.txt','w').write(secrets.token_hex(32))"
  echo "criado secrets/jwt_secret.txt"
fi

if [ ! -f secrets/internal_token.txt ]; then
  python3 -c "import secrets; open('secrets/internal_token.txt','w').write(secrets.token_hex(32))"
  echo "criado secrets/internal_token.txt"
fi

chmod 600 secrets/*.txt
echo "segredos prontos"
