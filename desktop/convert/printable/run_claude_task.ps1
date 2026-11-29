param(
    [Parameter(Mandatory = $true)][string]$PromptFile,
    [string]$Log = "assets\print\work\claude_last.log",
    [int]$MaxTurns = 40,
    [int]$BudgetUsd = 5
)

# Headless driver for Claude Code. Runs one prompt to completion, prints the
# answer and saves it. No GUI, no screenshots: this is the sanctioned route
# (claude -p), unlike driving the Desktop app.
#
# Tools are whitelisted rather than trusted: the Blender MCP plus the file
# tools needed to read scopes and write exports. Anything else is denied by
# --permission-mode dontAsk, so a run cannot wander.

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
Set-Location $repo

$claude = "$env:USERPROFILE\.local\bin\claude.exe"
if (-not (Test-Path $claude)) { throw "claude CLI not found at $claude" }
if (-not (Test-Path $PromptFile)) { throw "prompt file not found: $PromptFile" }

$text = Get-Content $PromptFile -Raw
$allowed = "mcp__blender__*,Read,Write,Edit,Glob,Grep,Bash"

Write-Host "claude -p ($PromptFile) -> $Log" -ForegroundColor Cyan
& $claude -p $text `
    --allowedTools $allowed `
    --permission-mode dontAsk `
    --max-turns $MaxTurns `
    --max-budget-usd $BudgetUsd `
    --output-format text 2>&1 | Tee-Object -FilePath $Log

if ($LASTEXITCODE -ne 0) {
    Write-Warning "claude exited $LASTEXITCODE (see $Log)"
}
Write-Host "`n--- log: $Log ---" -ForegroundColor Cyan
