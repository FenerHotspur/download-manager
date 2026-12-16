$ErrorActionPreference = "Continue"
$out = Join-Path $PSScriptRoot "Kopru-Tani-Sonuc.txt"
$L = @()
$L += "Zaman: $(Get-Date)"
$c = Get-NetTCPConnection -LocalPort 19876 -State Listen -ErrorAction SilentlyContinue
if ($c) { foreach ($x in $c) { $p = Get-Process -Id $x.OwningProcess -ErrorAction SilentlyContinue; $L += "Port 19876 dinleyen: PID $($x.OwningProcess) $($p.ProcessName) basladi $($p.StartTime)" } } else { $L += "Port 19876 DINLENMIYOR (uygulama kopruyu acmamis)" }
$L += "server.py son degisiklik: $((Get-Item (Join-Path $PSScriptRoot 'server.py')).LastWriteTime)"
$L += "server.py icinde 'return `"-`"' var mi: $((Select-String -Path (Join-Path $PSScriptRoot 'server.py') -Pattern 'return "-"' -Quiet))"
$key = (Get-Content "$env:USERPROFILE\.indirme-yoneticisi\anahtar.txt" -Raw).Trim()
$L += "Anahtar uzunlugu: $($key.Length)"
foreach ($t in @(
  @("Origin yok + dogru anahtar", @("-H","X-Token: $key")),
  @("Origin eklenti + dogru anahtar", @("-H","X-Token: $key","-H","Origin: chrome-extension://abc")),
  @("Origin eklenti + yanlis anahtar", @("-H","X-Token: x","-H","Origin: chrome-extension://abc")))) {
  $r = & curl.exe -s -o NUL -w "%{http_code}" @($t[1]) "http://127.0.0.1:19876/ping" 2>&1
  $L += "$($t[0]): HTTP $r"
}
$L | Set-Content -Path $out -Encoding UTF8
$L | ForEach-Object { Write-Host $_ }
Read-Host "Bitti (Enter)"
