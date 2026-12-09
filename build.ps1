# Android PIN Remover - build script
# Compila o executavel Windows com PyInstaller

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

Write-Host "== A verificar platform-tools ==" -ForegroundColor Cyan
if (-not (Test-Path "platform-tools\adb.exe")) {
    $zip = "$env:TEMP\platform-tools.zip"
    Invoke-WebRequest -Uri "https://dl.google.com/android/repository/platform-tools-latest-windows.zip" -OutFile $zip -UseBasicParsing
    Expand-Archive -Path $zip -DestinationPath $root -Force
    Remove-Item $zip -Force
}

Write-Host "== A instalar dependencias ==" -ForegroundColor Cyan
python -m pip install -r requirements.txt --quiet

Write-Host "== A compilar ==" -ForegroundColor Cyan
python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "AndroidPINRemover" `
    --add-data "optimised-pin-length-3.txt;." `
    --add-data "optimised-pin-length-4.txt;." `
    --add-data "optimised-pin-length-5.txt;." `
    --add-data "optimised-pin-length-6.txt;." `
    --hidden-import "customtkinter" `
    run.py

if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou" }

Write-Host "== A copiar platform-tools ==" -ForegroundColor Cyan
Copy-Item -Path "platform-tools" -Destination "dist\platform-tools" -Recurse -Force

Write-Host "== Build concluido: dist\AndroidPINRemover.exe ==" -ForegroundColor Green
