$ErrorActionPreference = "Continue"
$kok = $PSScriptRoot
$log = Join-Path $kok "Exe-Yap-Sonuc.txt"
Start-Transcript -Path $log -Force | Out-Null
Write-Host "Portable surum hazirlaniyor (1-3 dakika surebilir)..."
$py = $null
foreach ($c in @("python", "py")) { if (Get-Command $c -ErrorAction SilentlyContinue) { $py = $c; break } }
if (-not $py) { Write-Host "HATA: Python bulunamadi."; Stop-Transcript | Out-Null; Read-Host "Enter"; exit 1 }
if ($py -eq "py") { $pyArgs = @("-3") } else { $pyArgs = @() }
Write-Host "1/4 PyInstaller kuruluyor (resmi PyPI paketi, yalnizca senin kullanicin icin)..."
& $py @pyArgs -m pip install --user --upgrade pyinstaller 2>&1 | Select-Object -Last 3
Write-Host "2/4 Derleniyor..."
$cikti = Join-Path $kok "Portable"
$gecici = Join-Path $kok "_derleme"
Push-Location $kok
& $py @pyArgs -m PyInstaller --noconfirm --clean --onedir --windowed --name IndirmeYoneticisi --distpath $cikti --workpath $gecici --specpath $gecici app.py 2>&1 | Select-Object -Last 6
Pop-Location
$klasor = Join-Path $cikti "IndirmeYoneticisi"
$exe = Join-Path $klasor "IndirmeYoneticisi.exe"
if (-not (Test-Path $exe)) { Write-Host "HATA: exe olusmadi, yukaridaki mesajlara bak."; Stop-Transcript | Out-Null; Read-Host "Enter"; exit 1 }
Write-Host "3/4 Eklenti ve notlar kopyalaniyor..."
Copy-Item (Join-Path $kok "Chrome-Eklentisi") (Join-Path $klasor "Chrome-Eklentisi") -Recurse -Force
Copy-Item (Join-Path $kok "README.md") $klasor -Force -ErrorAction SilentlyContinue
Set-Content -Path (Join-Path $klasor "portable.txt") -Value "Bu dosya varsa tum veriler 'veri' klasorunde tutulur (tasinabilir mod)." -Encoding UTF8
Write-Host "4/4 Zip olusturuluyor..."
$zip = Join-Path $kok "Indirme-Yoneticisi-Portable.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $klasor -DestinationPath $zip -Force
Remove-Item $gecici -Recurse -Force -ErrorAction SilentlyContinue
$boyut = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host ""
Write-Host "BITTI"
Write-Host "Program : $exe"
Write-Host "Zip     : $zip ($boyut MB)"
Stop-Transcript | Out-Null
Read-Host "Kapatmak icin Enter"
