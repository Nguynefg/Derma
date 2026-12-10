# Quet dung luong o C, D, F va liet ke cac thu muc/tep co the la rac.
# CHI DOC, KHONG XOA GI. Ket qua ghi vao output\junk-report.txt
# Chay: powershell -ExecutionPolicy Bypass -File scripts\maintenance\find-junk.ps1

$ErrorActionPreference = 'SilentlyContinue'
$report = Join-Path $PSScriptRoot '..\output\junk-report.txt'
New-Item -ItemType Directory -Force -Path (Split-Path $report) | Out-Null
$lines = New-Object System.Collections.Generic.List[string]
function Out-Line($text) { $lines.Add($text); Write-Host $text }

function Get-Size($path) {
    if (-not (Test-Path -LiteralPath $path)) { return -1 }
    $item = Get-Item -LiteralPath $path -Force
    if (-not $item.PSIsContainer) { return [int64]$item.Length }
    $sum = (Get-ChildItem -LiteralPath $path -Recurse -Force -File | Measure-Object -Property Length -Sum).Sum
    if ($null -eq $sum) { return 0 }
    return [int64]$sum
}
function Fmt($bytes) {
    if ($bytes -ge 1GB) { return ('{0,8:N2} GB' -f ($bytes / 1GB)) }
    return ('{0,8:N0} MB' -f ($bytes / 1MB))
}

$started = Get-Date
Out-Line "BAO CAO DUNG LUONG - $started"
Out-Line ''
Out-Line '== Dung luong trong cac o =='
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -gt 0 } | ForEach-Object {
    Out-Line ('{0}:  trong {1}  /  tong {2}' -f $_.Name, (Fmt $_.Free), (Fmt ($_.Free + $_.Used)))
}

$H = $env:USERPROFILE; $L = $env:LOCALAPPDATA; $R = $env:APPDATA
$candidates = [ordered]@{
    'Tep tam cua ban (TEMP)'                 = $env:TEMP
    'Tep tam Windows'                        = 'C:\Windows\Temp'
    'Ban cap nhat Windows da tai'            = 'C:\Windows\SoftwareDistribution\Download'
    'Windows.old (ban Windows cu)'           = 'C:\Windows.old'
    'Bo nho dem pip'                         = "$L\pip\cache"
    'Bo nho dem npm'                         = "$L\npm-cache"
    'Bo nho dem npm (Roaming)'               = "$R\npm-cache"
    'Bo nho dem yarn'                        = "$L\Yarn\Cache"
    'Thu muc .cache (huggingface, torch...)' = "$H\.cache"
    'Goi conda da tai'                       = "$H\anaconda3\pkgs"
    'Goi NuGet'                              = "$H\.nuget\packages"
    'Gradle'                                 = "$H\.gradle\caches"
    'Bao cao loi (CrashDumps)'               = "$L\CrashDumps"
    'Bao cao loi Windows (WER)'              = 'C:\ProgramData\Microsoft\Windows\WER'
    'Cache shader DirectX'                   = "$L\D3DSCache"
    'Cache shader NVIDIA (DXCache)'          = "$L\NVIDIA\DXCache"
    'Cache shader NVIDIA (GLCache)'          = "$L\NVIDIA\GLCache"
    'Ban cai driver NVIDIA cu'               = 'C:\ProgramData\NVIDIA Corporation\Downloader'
    'Cache Microsoft Edge'                   = "$L\Microsoft\Edge\User Data\Default\Cache"
    'Cache Google Chrome'                    = "$L\Google\Chrome\User Data\Default\Cache"
    'Cache Discord'                          = "$R\discord\Cache"
    'Cache code Discord'                     = "$R\discord\Code Cache"
    'Cache VS Code'                          = "$R\Code\Cache"
    'Cache VS Code (CachedData)'             = "$R\Code\CachedData"
    'Ban cai VS Code cu'                     = "$L\Programs\Microsoft VS Code\_"
    'Tep tai ve (Downloads)'                 = "$H\Downloads"
    'Thung rac o C'                          = 'C:\$Recycle.Bin'
    'Thung rac o D'                          = 'D:\$Recycle.Bin'
    'Thung rac o F'                          = 'F:\$Recycle.Bin'
}
Out-Line ''
Out-Line '== Cac cho thuong chua rac =='
$found = @()
foreach ($name in $candidates.Keys) {
    $path = $candidates[$name]
    $size = Get-Size $path
    if ($size -gt 50MB) { $found += [pscustomobject]@{ Name = $name; Path = $path; Size = $size } }
}
# Cac thu muc *.old trong thu muc nguoi dung (ban sao luu cau hinh cu)
Get-ChildItem -LiteralPath $H -Directory -Force -Filter '*.old' | ForEach-Object {
    $size = Get-Size $_.FullName
    if ($size -gt 10MB) { $found += [pscustomobject]@{ Name = 'Thu muc cau hinh cu (.old)'; Path = $_.FullName; Size = $size } }
}
$found | Sort-Object Size -Descending | ForEach-Object { Out-Line ('{0}  {1,-40} {2}' -f (Fmt $_.Size), $_.Name, $_.Path) }

foreach ($f in 'C:\hiberfil.sys', 'C:\pagefile.sys', 'C:\swapfile.sys') {
    $s = Get-Size $f
    if ($s -gt 0) { Out-Line ('{0}  Tep he thong (khong xoa tay): {1}' -f (Fmt $s), $f) }
}

function Show-Top($root, $title, $count) {
    if (-not (Test-Path -LiteralPath $root)) { return }
    Out-Line ''
    Out-Line "== $title =="
    Get-ChildItem -LiteralPath $root -Directory -Force |
        Where-Object { $_.Name -notin @('Windows', '$Recycle.Bin', 'System Volume Information') } |
        ForEach-Object { [pscustomobject]@{ Path = $_.FullName; Size = (Get-Size $_.FullName) } } |
        Sort-Object Size -Descending | Select-Object -First $count |
        ForEach-Object { Out-Line ('{0}  {1}' -f (Fmt $_.Size), $_.Path) }
}
Show-Top $H 'Thu muc lon nhat trong thu muc nguoi dung' 15
Show-Top $L 'Thu muc lon nhat trong AppData\Local' 15
Show-Top $R 'Thu muc lon nhat trong AppData\Roaming' 10
Show-Top 'C:\' 'Thu muc lon nhat o C' 12
Show-Top 'D:\' 'Thu muc lon nhat o D' 15

Out-Line ''
Out-Line '== Tep lon nhat (tren 500 MB) o thu muc nguoi dung va o D =='
@($H, 'D:\') | ForEach-Object {
    Get-ChildItem -LiteralPath $_ -Recurse -Force -File | Where-Object { $_.Length -gt 500MB }
} | Sort-Object Length -Descending | Select-Object -First 30 |
    ForEach-Object { Out-Line ('{0}  {1}  (sua {2:yyyy-MM-dd})' -f (Fmt $_.Length), $_.FullName, $_.LastWriteTime) }

Out-Line ''
Out-Line ('Xong sau {0:N0} giay. Khong co tep nao bi xoa.' -f ((Get-Date) - $started).TotalSeconds)
[System.IO.File]::WriteAllLines($report, $lines, (New-Object System.Text.UTF8Encoding $true))
Write-Host ''
Write-Host "Da ghi bao cao vao: $report"
