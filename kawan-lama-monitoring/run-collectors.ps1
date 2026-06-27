<#
Start the data collector — ONE process, ONE database pool.

Every machine runs inside this single process; each is dummy or real per your
.env (COLLECTOR_MODE + COLLECTOR_REAL/MOCK/OFF). See collector/README.md.
Ctrl+C in the window stops everything.

Usage (from this folder):
    .\run-collectors.ps1                 # run per .env
    .\run-collectors.ps1 -List           # just print the plan and exit
    .\run-collectors.ps1 -Mode real      # default everything to real
    .\run-collectors.ps1 -Real feeler-vmx-1020,mitutoyo-cmm  # these real, rest default
    .\run-collectors.ps1 -Only mazak-vcn530              # run just one machine
    .\run-collectors.ps1 -NoWindow       # run hidden (no extra window)
#>
param(
    [string]   $PythonExe = "python",
    [string]   $Mode,                 # mock | real  (default for all machines)
    [string[]] $Real,                 # slugs to force real
    [string[]] $Mock,                 # slugs to force mock
    [string[]] $Only,                 # run only these slugs
    [switch]   $List,
    [switch]   $NoWindow
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$cmd = @("-m", "collector")
if ($Mode) { $cmd += @("--mode", $Mode) }
if ($Real) { $cmd += @("--real", ($Real -join ",")) }
if ($Mock) { $cmd += @("--mock", ($Mock -join ",")) }
if ($Only) { $cmd += @("--only", ($Only -join ",")) }
if ($List) { $cmd += "--list" }

# --list is a quick query: run it inline so you see the plan in this window.
if ($List) {
    & $PythonExe @cmd
    return
}

$style = if ($NoWindow) { "Hidden" } else { "Normal" }

function Start-Job-Proc([string[]] $jobArgs, [string] $label) {
    Write-Host "Starting $label : python $($jobArgs -join ' ')"
    Start-Process -FilePath $PythonExe -ArgumentList $jobArgs `
        -WorkingDirectory $PSScriptRoot -WindowStyle $style
}

# 1) Main collector — one process, one DB pool. Feeler VMX-1020 is REAL from
#    public.loggingtable_vmx1020 (per .env COLLECTOR_REAL); everything else dummy.
Start-Job-Proc $cmd "collector (one process, one DB pool)"

# 2) Real VMX-1020 OEE job -> public.oee_vmx1020 + bridged onto the floor OEE panel.
Start-Job-Proc @("-m", "collector.oee_vmx1020") "VMX-1020 OEE collector"

# 3) NC run-status bridge for GUT VMC1160 (Feeler VMX-1020 owns its own status).
Start-Job-Proc @("-m", "collector.status_nc") "NC run-status bridge"

Write-Host "All collectors started (main + VMX-1020 OEE + NC status)."
