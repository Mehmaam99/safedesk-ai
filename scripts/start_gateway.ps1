<#
.SYNOPSIS
  Start the local PropDesk LiteLLM Proxy gateway (FR-04).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts/start_gateway.ps1
  powershell -ExecutionPolicy Bypass -File scripts/start_gateway.ps1 -Port 4000

.NOTES
  Runs LiteLLM Proxy in an isolated uv tool environment (litellm[proxy]==1.115.1),
  so its mcp>=2 dependency never conflicts with this project's mcp<2 requirement.
  Models: primary (groq/openai/gpt-oss-20b) <-> strong (groq/openai/gpt-oss-120b).
  Binds to 127.0.0.1 only. Press Ctrl+C in this window to stop.
#>
param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 4000,
    [switch]$Langfuse
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

# Ensure .env values (GROQ_API_KEY etc.) are loaded by gateway.py via python-dotenv.
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$argsList = @("run", "python", "-m", "safedesk.gateway", "--host", $HostAddress, "--port", "$Port")
if ($Langfuse) {
    $argsList += "--langfuse"
}

& uv @argsList
exit $LASTEXITCODE
