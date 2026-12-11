# Builds an installable release APK (JavaScript bundled inside; no Metro needed).
# The default server address baked into the APK is your laptop's Wi-Fi address;
# it can be changed any time in the app (Settings > Server).
# Usage: BUILD_APK.bat            (64-bit phones: almost all phones since 2019)
#        BUILD_APK.bat -AllArch   (also old 32-bit phones; slower build, bigger APK)
param([switch]$AllArch, [string]$ServerUrl = "")
. "$PSScriptRoot\common.ps1"

$envs = Use-AndroidEnv
if (-not $envs.Sdk) { Bad "Android SDK not found. Install Android Studio first."; exit 1 }
if (-not $envs.Java) { Bad "Java not found. Install Android Studio (includes a JDK) or set JAVA_HOME."; exit 1 }
if (-not (Test-Path (Join-Path $App "node_modules"))) { Bad "Run SETUP.bat first."; exit 1 }

Step "Server address for the APK"
if (-not $ServerUrl) {
    $ip = Get-LanIPs | Select-Object -First 1
    $suggest = if ($ip) { "http://$($ip):8000" } else { "http://192.168.1.10:8000" }
    $in = Read-Host "Default server address [$suggest]"
    $ServerUrl = if ($in) { $in.Trim() } else { $suggest }
}
$cfg = Join-Path $App "src\generated\serverConfig.json"
"{ `"serverUrl`": `"$ServerUrl`" }" | Set-Content -Path $cfg -Encoding ASCII
Ok "APK will use $ServerUrl (changeable in the app)"

Step "Building release APK (10-25 minutes the first time; close other apps)"
$arch = if ($AllArch) { "arm64-v8a,armeabi-v7a" } else { "arm64-v8a" }
Push-Location (Join-Path $App "android")
& .\gradlew.bat assembleRelease "-PreactNativeArchitectures=$arch" --no-daemon
$code = $LASTEXITCODE
Pop-Location
"{ `"serverUrl`": `"http://localhost:8000`" }" | Set-Content -Path $cfg -Encoding ASCII   # restore dev default
if ($code -ne 0) { Bad "Gradle build failed. See docs\TROUBLESHOOTING.md."; exit 1 }

$apk = Join-Path $App "android\app\build\outputs\apk\release\app-release.apk"
$dist = Join-Path $Root "dist"
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$out = Join-Path $dist "SunoSaathiAI-1.0.0.apk"
Copy-Item $apk $out -Force
Ok "APK ready: $out ($([math]::Round((Get-Item $out).Length / 1MB, 1)) MB)"

if (Test-Cmd "adb") {
    $devs = & adb devices | Select-Object -Skip 1 | Where-Object { $_ -match "\tdevice$" }
    if ($devs) {
        $yn = Read-Host "Install on the connected phone now? (y/n)"
        if ($yn -eq "y") { & adb install -r $out; if ($LASTEXITCODE -eq 0) { Ok "Installed" } }
    }
}
Say "Or copy the APK to the phone and open it (allow 'Install unknown apps' for your file manager)."
