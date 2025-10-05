# FFmpeg Installation Script for Windows
# Run this script in PowerShell as Administrator

Write-Host "================================================" -ForegroundColor Cyan
Write-Host "   FFmpeg Installation Script for Aether Edit   " -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# Check if running as administrator
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "WARNING: This script is not running as Administrator." -ForegroundColor Yellow
    Write-Host "Some features may not work. Please run PowerShell as Administrator." -ForegroundColor Yellow
    Write-Host ""
}

# Installation directory
$installDir = "C:\ffmpeg"

Write-Host "This script will install FFmpeg to: $installDir" -ForegroundColor Green
Write-Host ""

# Check if ffmpeg already exists
$ffmpegExe = "$installDir\bin\ffmpeg.exe"
if (Test-Path $ffmpegExe) {
    Write-Host "FFmpeg is already installed at $installDir" -ForegroundColor Yellow
    $reinstall = Read-Host "Do you want to reinstall? (y/n)"
    if ($reinstall -ne "y") {
        Write-Host "Installation cancelled." -ForegroundColor Red
        exit
    }
}

Write-Host "Checking for Chocolatey package manager..." -ForegroundColor Cyan

# Try to use Chocolatey if available
if (Get-Command choco -ErrorAction SilentlyContinue) {
    Write-Host "Chocolatey found! Installing FFmpeg via Chocolatey..." -ForegroundColor Green
    choco install ffmpeg -y
    
    Write-Host ""
    Write-Host "FFmpeg installed successfully via Chocolatey!" -ForegroundColor Green
    Write-Host "Please restart your terminal and run: ffmpeg -version" -ForegroundColor Cyan
    exit
}

# Try to use Winget if available
Write-Host "Chocolatey not found. Checking for Winget..." -ForegroundColor Cyan
if (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host "Winget found! Installing FFmpeg via Winget..." -ForegroundColor Green
    winget install ffmpeg --accept-package-agreements --accept-source-agreements
    
    Write-Host ""
    Write-Host "FFmpeg installed successfully via Winget!" -ForegroundColor Green
    Write-Host "Please restart your terminal and run: ffmpeg -version" -ForegroundColor Cyan
    exit
}

# Manual installation instructions
Write-Host ""
Write-Host "Neither Chocolatey nor Winget was found." -ForegroundColor Yellow
Write-Host ""
Write-Host "MANUAL INSTALLATION STEPS:" -ForegroundColor Cyan
Write-Host "1. Open this link in your browser:" -ForegroundColor White
Write-Host "   https://www.gyan.dev/ffmpeg/builds/" -ForegroundColor Yellow
Write-Host ""
Write-Host "2. Download 'ffmpeg-release-full.7z'" -ForegroundColor White
Write-Host ""
Write-Host "3. Extract it to: $installDir" -ForegroundColor White
Write-Host ""
Write-Host "4. Add this to your PATH environment variable:" -ForegroundColor White
Write-Host "   $installDir\bin" -ForegroundColor Yellow
Write-Host ""
Write-Host "5. Restart your terminal and Aether Edit" -ForegroundColor White
Write-Host ""
Write-Host "See INSTALL_FFMPEG.md for detailed instructions." -ForegroundColor Cyan
Write-Host ""

# Offer to open the download page
$openBrowser = Read-Host "Do you want to open the FFmpeg download page now? (y/n)"
if ($openBrowser -eq "y") {
    Start-Process "https://www.gyan.dev/ffmpeg/builds/"
}

Write-Host ""
Write-Host "Script completed. Please follow the manual steps above." -ForegroundColor Green

