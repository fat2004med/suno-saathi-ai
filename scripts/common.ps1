# Shared helpers for the Suno Saathi AI Windows scripts (ASCII only on purpose:
# Windows PowerShell 5.1 reads scripts without a BOM as ANSI).

# "Continue": native tools (pip, npm, gradle) write warnings to stderr, which
# Windows PowerShell 5.1 would otherwise treat as fatal. Exit codes are checked instead.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$App = Join-Path $Root "android-app"
$Venv = Join-Path $Backend ".venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"

function Say($msg)  { Write-Host $msg }
function Ok($msg)   { Write-Host "[ OK ] $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Bad($msg)  { Write-Host "[FAIL] $msg" -ForegroundColor Red }
function Step($msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }

function Test-Cmd($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Get-PythonCmd {
    # Prefer the Windows "py" launcher with a supported version.
    foreach ($v in @("3.13", "3.12", "3.11")) {
        if (Test-Cmd "py") {
            & py "-$v" -c "import sys" 2>$null
            if ($LASTEXITCODE -eq 0) { return ,@("py", "-$v") }
        }
    }
    if (Test-Cmd "python") {
        $ver = & python -c "import sys;print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($ver -and ([version]$ver -ge [version]"3.11") -and ([version]$ver -lt [version]"3.14")) { return ,@("python") }
    }
    return $null
}

function Get-AndroidSdk {
    $candidates = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, (Join-Path $env:LOCALAPPDATA "Android\Sdk"))
    foreach ($c in $candidates) { if ($c -and (Test-Path (Join-Path $c "platform-tools"))) { return $c } }
    return $null
}

function Get-JavaHome {
    if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME "bin\java.exe"))) { return $env:JAVA_HOME }
    foreach ($c in @("C:\Program Files\Android\Android Studio\jbr", "C:\Program Files\Android\Android Studio\jre")) {
        if (Test-Path (Join-Path $c "bin\java.exe")) { return $c }
    }
    return $null
}

function Use-AndroidEnv {
    $sdk = Get-AndroidSdk
    $jh = Get-JavaHome
    if ($sdk) {
        $env:ANDROID_HOME = $sdk
        $env:Path = (Join-Path $sdk "platform-tools") + ";" + $env:Path
    }
    if ($jh) {
        $env:JAVA_HOME = $jh
        $env:Path = (Join-Path $jh "bin") + ";" + $env:Path
    }
    return @{ Sdk = $sdk; Java = $jh }
}

function Get-LanIPs {
    try {
        return Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
            Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.PrefixOrigin -ne "WellKnown" } |
            Sort-Object -Property @{Expression = { if ($_.InterfaceAlias -match "Wi-?Fi|WLAN") { 0 } else { 1 } }} |
            Select-Object -ExpandProperty IPAddress
    } catch { return @() }
}

function Test-Backend($url = "http://127.0.0.1:8000/health") {
    try {
        $r = Invoke-RestMethod -Uri $url -TimeoutSec 3
        return ($r.status -eq "ok" -or $r.status -eq "degraded")
    } catch { return $false }
}

function Set-EnvValue($file, $key, $value) {
    $lines = Get-Content $file
    $found = $false
    $out = foreach ($l in $lines) {
        if ($l -match "^\s*$key\s*=") { $found = $true; "$key=$value" } else { $l }
    }
    if (-not $found) { $out += "$key=$value" }
    Set-Content -Path $file -Value $out -Encoding UTF8
}
