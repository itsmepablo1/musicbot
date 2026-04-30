# ============================================================
# push.ps1 — Push otomatis ke Git (Windows PowerShell)
# ============================================================
# Cara pakai:
#   .\push.ps1
#   .\push.ps1 "pesan commit kustom"

param(
    [string]$Message = ""
)

# Auto-generate commit message jika kosong
if (-not $Message) {
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm"
    $Message = "update: $timestamp"
}

Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "  Git Auto Push — Bot Music"           -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""

# Cek apakah sudah init git
if (-not (Test-Path ".git")) {
    Write-Host "[!] Git belum diinit. Menjalankan git init..." -ForegroundColor Yellow
    git init
    Write-Host "[?] Masukkan URL repo GitHub kamu:" -ForegroundColor Yellow
    $repoUrl = Read-Host "   URL"
    git remote add origin $repoUrl
    git branch -M main
}

# Status
Write-Host "[*] Status perubahan:" -ForegroundColor Gray
git status --short

Write-Host ""
Write-Host "[*] Menambahkan semua file..." -ForegroundColor Gray
git add .

Write-Host "[*] Commit: $Message" -ForegroundColor Gray
git commit -m $Message

Write-Host "[*] Push ke GitHub..." -ForegroundColor Gray
git push -u origin main 2>&1

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "[OK] Berhasil push ke GitHub!" -ForegroundColor Green
    Write-Host ""
    Write-Host "  Sekarang di VPS jalankan:" -ForegroundColor Cyan
    Write-Host "  ./run.sh" -ForegroundColor White
} else {
    Write-Host ""
    Write-Host "[ERR] Push gagal. Cek error di atas." -ForegroundColor Red
}

Write-Host ""
