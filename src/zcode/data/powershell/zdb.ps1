# zdb.ps1 — Z Code PowerShell debugger core (3.81.0).
# Real debugging using PowerShell's own engine: Set-PSBreakpoint is armed on
# EVERY statement line (found through the language parser AST), and a handler
# decides at runtime whether to stop (mode: step/next/out/continue +
# user breakpoints, depth from Get-PSCallStack). Pure PowerShell, nothing to
# install beyond pwsh itself.
#
# Protocol: tab-separated lines. Commands read from fd $env:ZDB_CMD_FD,
# events written to fd $env:ZDB_EVT_FD; the debugged script keeps its own
# stdout/stderr.
#
# Env: ZDB_TARGET (script to debug), ZDB_BPS (comma-separated breakpoint
# lines), ZDB_CMD_FD, ZDB_EVT_FD, ZDB_ARGS (optional, not used yet).

$ErrorActionPreference = 'Stop'

$global:Zdb = @{
    mode        = 'step'          # step | next | out | continue  (entry stop = step)
    depth       = 0
    breakpoints = @()
    conds       = @{}             # line -> condition string (empty = unconditional)
    running     = $true
}

# --- open protocol fds (Linux: /proc/self/fd) ---
$cmdFs = [System.IO.FileStream]::new("/proc/self/fd/$env:ZDB_CMD_FD", [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read)
$global:Zdb.sr = [System.IO.StreamReader]::new($cmdFs)
$evtFs = [System.IO.FileStream]::new("/proc/self/fd/$env:ZDB_EVT_FD", [System.IO.FileMode]::Open, [System.IO.FileAccess]::Write)
$global:Zdb.evt = [System.IO.StreamWriter]::new($evtFs)
$global:Zdb.evt.AutoFlush = $true

function Zdb-Emit([string[]]$parts) {
    $global:Zdb.evt.WriteLine(($parts -join "`t"))
}

function Zdb-Short([string]$s) {
    $s = $s -replace "`t", " " -replace "`r?`n", " | "
    if ($s.Length -gt 200) { $s = $s.Substring(0, 200) + "..." }
    return $s
}

$skipVars = @('Zdb', 'ZdbHandler', 'PSItem', '_', 'args', 'this', 'input', 'PSBoundParameters',
              'MyInvocation', 'PSCommandPath', 'PSScriptRoot', 'cmdFs', 'evtFs', 'skipVars',
              'Error', 'Host', 'PID', 'PWD', 'true', 'false', 'null', 'HOME')

# --- the breakpoint handler: runs in the scope where execution stopped ---
$global:ZdbHandler = {
    param([int]$line)
    if (-not $global:Zdb.running) { return }
    $depth = (Get-PSCallStack).Count
    $m = $global:Zdb.mode
    $stop = $false
    if ($m -eq 'step') { $stop = $true }
    elseif ($m -eq 'next' -and $depth -le $global:Zdb.depth) { $stop = $true }
    elseif ($m -eq 'out' -and $depth -lt $global:Zdb.depth) { $stop = $true }
    if (-not $stop -and ($global:Zdb.breakpoints -contains $line)) {
        $c = $global:Zdb.conds[$line]
        if ([string]::IsNullOrEmpty($c)) {
            $stop = $true
        } else {
            $ok = $false
            try { $r = Invoke-Expression $c; if ($r) { $ok = $true } } catch { $ok = $false }
            if ($ok) { $stop = $true }
        }
    }
    if (-not $stop) { return }

    Zdb-Emit @('stopped', "$line", "$depth")
    while ($true) {
        $cmdline = $global:Zdb.sr.ReadLine()
        if ($null -eq $cmdline) { $global:Zdb.running = $false; exit 0 }
        $p = $cmdline -split "`t"
        switch ($p[0]) {
            'continue' { $global:Zdb.mode = 'continue'; return }
            'step'     { $global:Zdb.mode = 'step'; return }
            'next'     { $global:Zdb.mode = 'next'; $global:Zdb.depth = $depth; return }
            'out'      { $global:Zdb.mode = 'out'; $global:Zdb.depth = $depth; return }
            'variables' {
                $n = 0
                Get-Variable | Where-Object { $skipVars -notcontains $_.Name } | ForEach-Object {
                    $v = $_.Value
                    $t = if ($null -eq $v) { 'null' } else { $v.GetType().Name }
                    Zdb-Emit @('var', $_.Name, $t, (Zdb-Short "$v"))
                    $n++
                }
                Zdb-Emit @('vars', "$n")
            }
            'stack' {
                $frames = Get-PSCallStack
                for ($i = 0; $i -lt $frames.Count; $i++) {
                    Zdb-Emit @('frame', "$i", (Zdb-Short "$($frames[$i].Command)"))
                }
                Zdb-Emit @('stack', "$($frames.Count)")
            }
            'eval' {
                $expr = ($p[1..($p.Count - 1)] -join "`t")
                try {
                    $r = Invoke-Expression $expr
                    Zdb-Emit @('eval', 'ok', (Zdb-Short "$r"))
                } catch {
                    Zdb-Emit @('eval', 'error', (Zdb-Short $_.Exception.Message))
                }
            }
            'setbps' {
                $bps = @()
                $conds = @{}
                if ($p.Count -gt 1) {
                    $rest = $p[1..($p.Count - 1)]
                    for ($i = 0; $i + 1 -lt $rest.Count; $i += 2) {
                        $n = 0
                        if ([int]::TryParse($rest[$i], [ref]$n)) {
                            $bps += $n
                            $conds[$n] = $rest[$i + 1]
                        }
                    }
                }
                $global:Zdb.breakpoints = $bps
                $global:Zdb.conds = $conds
                Zdb-Emit @('bps', ($bps -join ','))
            }
            'quit' { $global:Zdb.running = $false; exit 0 }
        }
    }
}

# --- parse the target and arm a breakpoint on every statement line ---
$target = $env:ZDB_TARGET
$tokens = $null; $parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($target, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors -and $parseErrors.Count -gt 0) {
    $pe = $parseErrors[0]
    Zdb-Emit @('error', "$($pe.Extent.StartLineNumber)", (Zdb-Short $pe.Message))
    Zdb-Emit @('exited', '1')
    exit 1
}
$lines = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.StatementAst] }, $true) |
    ForEach-Object { $_.Extent.StartLineNumber } | Sort-Object -Unique

foreach ($x in ($env:ZDB_BPS -split ',')) {
    $n = 0
    if ([int]::TryParse($x, [ref]$n)) { $global:Zdb.breakpoints += $n }
}

Set-PSBreakpoint -Script $target -Line $lines -Action {
    & $global:ZdbHandler $_.Line
} | Out-Null

# --- run the script ---
$status = 0
try {
    & $target
} catch {
    $ln = $_.InvocationInfo.ScriptLineNumber
    Zdb-Emit @('error', "$ln", (Zdb-Short $_.Exception.Message))
    $status = 1
}
Zdb-Emit @('exited', "$status")
exit $status
