# Installs second-brain for Claude Code and/or Codex (and optionally Antigravity): skill, hooks, settings, rules copies.
# It finds Python 3.9+ and runs tools\setup.py, which detects your setup, asks a few questions, shows what will
# change, applies it, and moves existing learned rules into the vault.
# Usage: powershell -ExecutionPolicy Bypass -File install.ps1 [-Yes] [-Codex] [-Antigravity] [-All] [-Remove]
# -Yes answers no questions (defaults: previous ~/.second-brain/config.json values, then detected values).
# -Codex installs the Codex part even if Codex was not detected. -Antigravity also copies the skill to ~/.gemini.
# -Agents claude,codex  -ModelBackend claude|codex  -Model NAME  -Vault DIR preset the answers.
# -All is -Codex -Antigravity. -Remove only unregisters the hooks (files are never deleted).
# Personal settings live in ~/.second-brain/ (config.json, local.md). Files are edited only after a .bak-<timestamp> copy.
[CmdletBinding(PositionalBinding=$false)]
param([switch]$Codex, [switch]$Antigravity, [switch]$All, [switch]$Yes, [switch]$Remove,
      [string[]]$Agents, [string]$ModelBackend, [string]$Model, [string]$Vault)
$ErrorActionPreference = 'Stop'

# Native calls run with ErrorActionPreference 'Continue': when the caller redirects stderr (2>&1, *>), each stderr line
# (the Store alias notice, argparse usage) becomes an error record, and 'Stop' would end the script before the exit code.
$python = $null
foreach ($candidate in 'python', 'py -3') {  # python.org's default install may leave only the py launcher on PATH
    # The extra arguments must be an array: splatting the plain string '-3' passes '-' and '3' (py then starts a REPL)
    $parts = @($candidate -split ' ')
    $exe = $parts[0]
    $exeArgs = @($parts | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    $ErrorActionPreference = 'Continue'
    & $exe @exeArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)"
    $found = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if ($found) { $python = $candidate; break }
}
if (-not $python) { throw 'Python 3.9+ not found as "python" or "py -3" (the Microsoft Store alias does not count). Install it and run again.' }
$parts = @($python -split ' ')
$exe = $parts[0]
$exeArgs = @($parts | Select-Object -Skip 1)

$action = if ($Remove) { 'remove' } else { 'install' }
$flags = @()
if ($Codex -or $All) { $flags += '--codex' }
if ($Antigravity -or $All) { $flags += '--antigravity' }
if ($Yes) { $flags += '--yes' }
if ($Agents) { $flags += '--agents', ($Agents -join ',') }
if ($ModelBackend) { $flags += '--model-backend', $ModelBackend }
if ($Model) { $flags += '--model', $Model }
if ($Vault) {
    # A trailing backslash before the closing quote breaks native argument quoting, and a stray trailing quote can be
    # left by the calling shell (paths cannot contain a quote). A bare drive (X: or X:\) stays the drive root X:\
    $v = $Vault.TrimEnd([char]34)
    if ($v -match '^[A-Za-z]:\\*$') { $v = $v.Substring(0, 2) + '\' } else { $v = $v.TrimEnd([char]92) }
    $flags += '--vault', $v
}
$setup = Join-Path $PSScriptRoot 'tools\setup.py'
$claudeDir = Join-Path $HOME '.claude'
# setup.py writes UTF-8. When the caller captures the output (2>&1, $x = ..., Tee-Object), PowerShell decodes it with
# [Console]::OutputEncoding (code page 949 on a Korean console), so use UTF-8 during the call and restore it afterwards.
# Setting it fails when there is no console; then nothing is changed.
$savedEncoding = $null
try {
    $savedEncoding = [Console]::OutputEncoding
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
} catch { $savedEncoding = $null }
$ErrorActionPreference = 'Continue'
try {
    & $exe @exeArgs $setup $action --python $python --home $HOME --claude-dir $claudeDir @flags
    $code = $LASTEXITCODE
} finally {
    $ErrorActionPreference = 'Stop'
    if ($savedEncoding) { try { [Console]::OutputEncoding = $savedEncoding } catch { } }
}
# Pass setup.py's exit code through unchanged (2 input error, 3 some steps failed, 1 other stop). setup.py already
# printed why and what to do, so no PowerShell error block is added (a throw would also turn every code into 1)
if ($code -ne 0) { exit $code }
