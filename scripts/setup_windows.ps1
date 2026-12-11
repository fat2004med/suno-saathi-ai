# One-time setup for Suno Saathi AI on Windows 10.
#   - checks tools, creates the Python virtual environment, installs packages
#   - creates backend\.env with a random secret, optionally asks for a free AI key
#   - creates/migrates the database, installs the app's npm packages
# Usage: double-click SETUP.bat  (or)  powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
. "$PSScriptRoot\common.ps1"

Step "1/6 Checking tools"
$py = Get-PythonCmd
if (-not $py) { Bad "Python 3.11-3.13 is required. Install it from https://www.python.org/downloads/windows/ (tick 'Add python.exe to PATH') and run this again."; exit 1 }
Ok ("Python: " + (& $py[0] $py[1..9] --version 2>&1))
if (-not (Test-Cmd "node")) { Bad "Node.js 22 LTS is required: https://nodejs.org  (then run this again)"; exit 1 }
Ok ("Node.js " + (& node --version))
$envs = Use-AndroidEnv
if (-not $envs.Sdk) { Warn "Android SDK not found yet - the backend will still be set up. Install Android Studio before building the app." }
if (-not $envs.Java) { Warn "Java not found yet - Android Studio includes one (C:\Program Files\Android\Android Studio\jbr)." }

Step "2/6 Backend: virtual environment and packages"
if (-not (Test-Path $VenvPython)) {
    & $py[0] $py[1..9] -m venv $Venv
    if ($LASTEXITCODE -ne 0) { Bad "Could not create the virtual environment."; exit 1 }
}
& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -r (Join-Path $Backend "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { Bad "Installing Python packages failed. Check your internet connection and run setup again."; exit 1 }
Ok "Python packages installed"

Step "3/6 Backend: configuration (backend\.env)"
$envFile = Join-Path $Backend ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $Backend ".env.example") $envFile
    $secret = & $VenvPython -c "import secrets;print(secrets.token_urlsafe(48))"
    Set-EnvValue $envFile "JWT_SECRET" $secret
    Ok "Created backend\.env with a random JWT secret"
    Write-Host ""
    Write-Host "  OPTIONAL: real AI conversations + Urdu speech recognition use a FREE Groq key." -ForegroundColor White
    Write-Host "  Get one at https://console.groq.com (sign up -> API Keys -> Create). Free tier has daily limits." -ForegroundColor White
    $key = Read-Host "  Paste your Groq API key now, or just press Enter to start in TEST MODE"
    if ($key -and $key.Trim().Length -gt 10) {
        Set-EnvValue $envFile "LLM_PROVIDER" "openai_compatible"
        Set-EnvValue $envFile "LLM_API_KEY" $key.Trim()
        Set-EnvValue $envFile "STT_PROVIDER" "openai_compatible"
        Ok "AI key saved in backend\.env (it never goes into the phone app)"
    } else {
        Warn "TEST MODE: replies will be basic until you add a key in backend\.env (see docs\SETUP.md)."
    }
} else { Ok "backend\.env already exists (not changed)" }

Step "4/6 Backend: database"
Push-Location $Backend
& $VenvPython init_db.py --check
$dbOk = $LASTEXITCODE
Pop-Location
if ($dbOk -ne 0) { Bad "Database initialization failed (see message above)."; exit 1 }

Step "5/6 App: npm packages (this can take a few minutes)"
Push-Location $App
if (Test-Path "package-lock.json") { & npm ci --no-audit --no-fund } else { & npm install --no-audit --no-fund }
$npmOk = $LASTEXITCODE
Pop-Location
if ($npmOk -ne 0) { Bad "npm install failed. Check the internet connection and run setup again."; exit 1 }
Ok "App packages installed"

Step "6/6 Android project"
if ($envs.Sdk) {
    $lp = Join-Path $App "android\local.properties"
    "sdk.dir=" + ($envs.Sdk -replace "\\", "\\\\") | Set-Content -Path $lp -Encoding ASCII
    Ok "android\local.properties points to $($envs.Sdk)"
} else { Warn "Skipped (Android SDK not installed yet)" }

Write-Host ""
Ok "Setup complete."
Write-Host "Next:" -ForegroundColor White
Write-Host "  1) START_BACKEND.bat   - starts the server on this laptop"
Write-Host "  2) START_ANDROID.bat   - installs and opens the app on a USB-connected phone"
Write-Host "     or BUILD_APK.bat    - builds an installable APK"
