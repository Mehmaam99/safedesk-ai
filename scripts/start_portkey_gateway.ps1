# Start Portkey open-source gateway locally (Docker required).
# Repo: https://github.com/Portkey-AI/gateway
# After first clone:
#   git clone https://github.com/Portkey-AI/gateway.git
#   cd gateway
#   docker compose up -d
#
# Default local URL (check Portkey docs if different):
#   http://127.0.0.1:8787/v1

Write-Host "Portkey OSS gateway ko Docker se run karo:"
Write-Host "  git clone https://github.com/Portkey-AI/gateway.git"
Write-Host "  cd gateway"
Write-Host "  docker compose up -d"
Write-Host ""
Write-Host "Phir .env me set karo: USE_PORTKEY=true, PORTKEY_BASE_URL=http://127.0.0.1:8787/v1"