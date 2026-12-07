<#
.SYNOPSIS
    Mengatur jadwal otomatis bulanan (Windows Task Scheduler) untuk menarik data kargo
    Bandara Berau (BEJ) & Samarinda (AAP) dari Kemenhub DJPU dan memperbarui Golden Dataset Power BI.

.DESCRIPTION
    Mendaftarkan tugas Windows Task Scheduler bernama "BerauCargo_MonthlyLiveRefresh"
    yang berjalan otomatis setiap tanggal 7 dan tanggal 20 pukul 08:00 waktu lokal.
    - Fitur StartWhenAvailable aktif: bila laptop sedang mati pada jam jadwal,
      penarikan otomatis berjalan segera setelah laptop dinyalakan.
    - Berjalan di baterai (tidak gagal saat laptop tidak di-charge).
    - Retry otomatis 2x (interval 30 menit) jika koneksi internet sempat terputus.
    - Tidak memerlukan hak Administrator (berjalan di konteks user saat ini).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File "G:\My Drive\Aviation\Docs\berau_statistics\scripts\setup_monthly_schedule.ps1" -Install
    powershell -ExecutionPolicy Bypass -File "G:\My Drive\Aviation\Docs\berau_statistics\scripts\setup_monthly_schedule.ps1" -Status
    powershell -ExecutionPolicy Bypass -File "G:\My Drive\Aviation\Docs\berau_statistics\scripts\setup_monthly_schedule.ps1" -RunNow
    powershell -ExecutionPolicy Bypass -File "G:\My Drive\Aviation\Docs\berau_statistics\scripts\setup_monthly_schedule.ps1" -Remove
#>

[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Status,
    [switch]$RunNow,
    [switch]$Remove,
    [int[]]$DaysOfMonth = @(7, 20),
    [string]$RunTime = "08:00"
)

$ErrorActionPreference = "Stop"
$TaskName = "BerauCargo_MonthlyLiveRefresh"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RefreshScript = Join-Path $ProjectRoot "src\refresh_all.py"
$LogFile = Join-Path $ProjectRoot "data\audit\refresh_history.log"

if (-not ($Install -or $Status -or $RunNow -or $Remove)) {
    Write-Host "Pilih salah satu aksi: -Install | -Status | -RunNow | -Remove" -ForegroundColor Yellow
    exit 1
}

function Get-SchedulerService {
    $svc = New-Object -ComObject "Schedule.Service"
    $svc.Connect()
    return $svc
}

if ($Remove) {
    $svc = Get-SchedulerService
    $folder = $svc.GetFolder("\")
    try {
        $folder.DeleteTask($TaskName, 0)
        Write-Host "[OK] Jadwal '$TaskName' berhasil dihapus dari Windows Task Scheduler." -ForegroundColor Green
    }
    catch {
        Write-Host "[INFO] Jadwal '$TaskName' tidak ditemukan (mungkin sudah dihapus)." -ForegroundColor Yellow
    }
    exit 0
}

if ($Install) {
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        Write-Error "Python tidak ditemukan di PATH. Pastikan Python 3 sudah terpasang."
        exit 1
    }
    $PythonExe = $pythonCmd.Source
    if (-not (Test-Path $RefreshScript)) {
        Write-Error "Skrip refresh tidak ditemukan: $RefreshScript"
        exit 1
    }

    # Hitung bitmask hari dalam bulan (bit 0 = tgl 1, bit 6 = tgl 7, bit 19 = tgl 20)
    $daysBitmask = 0
    foreach ($d in $DaysOfMonth) {
        if ($d -lt 1 -or $d -gt 31) { throw "Hari tidak valid: $d" }
        $daysBitmask = $daysBitmask -bor (1 -shl ($d - 1))
    }

    $svc = Get-SchedulerService
    $folder = $svc.GetFolder("\")
    $taskDef = $svc.NewTask(0)

    $taskDef.RegistrationInfo.Description = "Penarikan otomatis bulanan data kargo BEJ (Berau) & AAP (Samarinda) dari Kemenhub DJPU untuk Golden Dataset Power BI."
    $taskDef.RegistrationInfo.Author = $env:USERNAME

    # Settings: laptop-friendly (run on battery, catch up missed runs, retry if offline)
    $settings = $taskDef.Settings
    $settings.Enabled = $true
    $settings.StartWhenAvailable = $true
    $settings.DisallowStartIfOnBatteries = $false
    $settings.StopIfGoingOnBatteries = $false
    $settings.RunOnlyIfNetworkAvailable = $true
    $settings.ExecutionTimeLimit = "PT15M"
    $settings.RestartCount = 2
    $settings.RestartInterval = "PT30M"
    $settings.MultipleInstances = 2 # IgnoreNew

    # Trigger tipe 4 = Monthly (TASK_TRIGGER_MONTHLY)
    $trigger = $taskDef.Triggers.Create(4)
    $startBoundary = (Get-Date -Format "yyyy-MM-dd") + "T" + $RunTime + ":00"
    $trigger.StartBoundary = $startBoundary
    $trigger.DaysOfMonth = $daysBitmask
    $trigger.MonthsOfYear = 4095 # Semua 12 bulan (bit 0..11)
    $trigger.Enabled = $true

    # Action tipe 0 = Exec
    $action = $taskDef.Actions.Create(0)
    $action.Path = $PythonExe
    $action.Arguments = "`"$RefreshScript`""
    $action.WorkingDirectory = $ProjectRoot

    # TASK_CREATE_OR_UPDATE = 6, TASK_LOGON_INTERACTIVE_TOKEN = 3
    $folder.RegisterTaskDefinition($TaskName, $taskDef, 6, $null, $null, 3) | Out-Null

    Write-Host "[SUCCESS] Jadwal otomatis '$TaskName' berhasil didaftarkan!" -ForegroundColor Green
    Write-Host "  Python     : $PythonExe"
    Write-Host "  Skrip      : $RefreshScript"
    Write-Host "  Jadwal     : Setiap tanggal $($DaysOfMonth -join ', ') pukul $RunTime"
    Write-Host "  Log Histori: $LogFile"
    Write-Host "  Catatan    : Jika laptop mati pada jam jadwal, tugas otomatis jalan saat laptop menyala & online."
}

if ($RunNow) {
    $svc = Get-SchedulerService
    $folder = $svc.GetFolder("\")
    $task = $folder.GetTask($TaskName)
    $task.Run($null) | Out-Null
    Write-Host "[OK] Tugas '$TaskName' dipicu berjalan sekarang. Pantau hasil di: $LogFile" -ForegroundColor Cyan
}

if ($Status) {
    $svc = Get-SchedulerService
    $folder = $svc.GetFolder("\")
    try {
        $task = $folder.GetTask($TaskName)
        $stateMap = @{ 0 = "Unknown"; 1 = "Disabled"; 2 = "Queued"; 3 = "Ready"; 4 = "Running" }
        Write-Host "=== Status Jadwal Otomatis Power BI Live Dataset ===" -ForegroundColor Cyan
        Write-Host "Nama Tugas      : $($task.Name)"
        Write-Host "Status          : $($stateMap[[int]$task.State])"
        Write-Host "Jadwal Berikut  : $($task.NextRunTime)"
        Write-Host "Eksekusi Terakhir: $($task.LastRunTime)"
        Write-Host "Kode Hasil Akhir: $($task.LastTaskResult) (0 = Sukses)"
        if (Test-Path $LogFile) {
            Write-Host "`n--- 15 Baris Terakhir refresh_history.log ---" -ForegroundColor Gray
            Get-Content $LogFile -Tail 15
        }
    }
    catch {
        Write-Host "[INFO] Jadwal '$TaskName' belum terdaftar. Jalankan dengan parameter -Install terlebih dahulu." -ForegroundColor Yellow
    }
}
