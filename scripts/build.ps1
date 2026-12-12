#Requires -Version 5.1
# ============================================================
# build.ps1 — SituationBoard の配布パッケージを Windows で作る
#
# ビルドはエアギャップ内では行わない。
# エアギャップ外の Windows マシンで実行し、zip だけを持ち込む。
# 既定は client-setup と standalone（Python 同梱）の両方を作る。
# 片方だけ作るときは -Profile client-setup か -Profile standalone を渡す。
# client-setup が手元にあるときは -ClientSetupZip か -SourceDir で渡す。
# 無いときはビルド機の Python から必要な部品を集めて runtime を作る。
#
# 使い方:
#   powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 -Profile standalone
#   powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1 -ClientSetupZip C:\path\to\client-setup.zip
#
# 参考: 別プロジェクトの配布スクリプト（pack-distribute.ps1）の構成に合わせる。
# NOTE: このファイルは UTF-8 BOM 付きで保存すること。
# ============================================================
[CmdletBinding()]
param(
    [ValidateSet("all", "client-setup", "standalone")]
    [Alias("Profile")]
    [string]$PackageProfile = "all",

    [string]$Version = "",

    [string]$ClientSetupZip = "",

    [string]$SourceDir = $env:EDGEAI_HOME,

    [string]$PythonExe = "",

    [string]$Pywin32Wheel = "",

    [string]$OutDir = "",

    [string]$StageDir = "",

    [string]$NotesFile = "",

    [switch]$Critical,

    [switch]$SkipPrecheck,

    [switch]$SkipRetrospective
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($OutDir)) { $OutDir = Join-Path $Root "dist" }

function Resolve-FullPath([string]$Path) {
    if ([System.IO.Path]::IsPathRooted($Path)) {
        return [System.IO.Path]::GetFullPath($Path)
    }
    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location) $Path))
}

function Get-SourceVersion {
    $init = Join-Path $Root "src\situation_board\__init__.py"
    if (-not (Test-Path $init)) { throw "版数のファイルがありません: $init" }
    $match = Select-String -Path $init -Pattern '__version__\s*=\s*"([^"]+)"'
    if (-not $match) { throw "版数を読めません: $init" }
    return $match.Matches[0].Groups[1].Value
}

function Format-Elapsed([TimeSpan]$Span) {
    if ($Span.TotalMinutes -ge 1) { return ("{0:N1} 分" -f $Span.TotalMinutes) }
    return ("{0:N1} 秒" -f $Span.TotalSeconds)
}

$script:LogLines = @()
$script:StepTimes = [ordered]@{}
function Write-Log([string]$Line) {
    $stamped = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $Line
    $script:LogLines += $stamped
    Write-Host $stamped
}

function Invoke-Step([string]$Name, [scriptblock]$Body) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Log ("開始: " + $Name)
    try {
        & $Body
        $sw.Stop()
        $script:StepTimes[$Name] = $sw.Elapsed
        Write-Log ("完了: " + $Name + "（" + (Format-Elapsed $sw.Elapsed) + "）")
    } catch {
        $sw.Stop()
        $script:StepTimes[$Name] = $sw.Elapsed
        Write-Log ("失敗: " + $Name + "（" + (Format-Elapsed $sw.Elapsed) + "）: " + $_.Exception.Message)
        throw
    }
}

function Resolve-Python {
    param([string]$Explicit, [string]$EdgeAiHome)
    if (-not [string]::IsNullOrWhiteSpace($Explicit)) {
        $candidate = Resolve-FullPath $Explicit
        if (-not (Test-Path $candidate)) { throw "Python がありません: $candidate" }
        return [pscustomobject]@{ Exe = $candidate; Args = @() }
    }
    if (-not [string]::IsNullOrWhiteSpace($EdgeAiHome)) {
        $candidate = Join-Path $EdgeAiHome "bin\python\python\python.exe"
        if (Test-Path $candidate) {
            return [pscustomobject]@{ Exe = $candidate; Args = @() }
        }
    }
    $venvPython = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path $venvPython) {
        & $venvPython -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            return [pscustomobject]@{ Exe = $venvPython; Args = @() }
        }
    }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($null -ne $py) {
        & $py.Source -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            return [pscustomobject]@{ Exe = $py.Source; Args = @("-3") }
        }
    }
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($null -ne $python) {
        & $python.Source -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            return [pscustomobject]@{ Exe = $python.Source; Args = @() }
        }
    }
    throw "Python 3.10 以上が見つかりません。-PythonExe を指定してください。"
}

function Invoke-Python([pscustomobject]$Python, [string[]]$Arguments) {
    $allArgs = @($Python.Args) + @($Arguments)
    & $Python.Exe @allArgs
    if ($LASTEXITCODE -ne 0) {
        throw ("Python の実行に失敗しました（exit=" + $LASTEXITCODE + "）: " + ($Arguments -join " "))
    }
}

$Version = if ([string]::IsNullOrWhiteSpace($Version)) { Get-SourceVersion } else { $Version }
if ($Version -notmatch '^[0-9A-Za-z][0-9A-Za-z._-]*$') {
    throw "版数は英数字と . _ - だけで指定してください: $Version"
}
$OutDir = Resolve-FullPath $OutDir
if (-not [string]::IsNullOrWhiteSpace($ClientSetupZip)) { $ClientSetupZip = Resolve-FullPath $ClientSetupZip }
if (-not [string]::IsNullOrWhiteSpace($SourceDir)) { $SourceDir = Resolve-FullPath $SourceDir }
if (-not [string]::IsNullOrWhiteSpace($PythonExe)) { $PythonExe = Resolve-FullPath $PythonExe }
if (-not [string]::IsNullOrWhiteSpace($StageDir)) { $StageDir = Resolve-FullPath $StageDir }
if (-not [string]::IsNullOrWhiteSpace($Pywin32Wheel)) { $Pywin32Wheel = Resolve-FullPath $Pywin32Wheel }
if ([string]::IsNullOrWhiteSpace($SourceDir) -and -not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
    $SourceDir = Join-Path $env:LOCALAPPDATA "EdgeAI"
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$LogPath = Join-Path $OutDir ("pack-distribute-" + $PackageProfile + "-" + $Version + ".log")
$Started = Get-Date

Write-Log "== SituationBoard 配布パッケージの組立て =="
Write-Log ("環境: PowerShell {0} / {1}" -f $PSVersionTable.PSVersion, [System.Environment]::OSVersion.VersionString)
Write-Log ("引数: Profile={0} / Version={1} / OutDir={2} / SkipPrecheck={3}" -f $PackageProfile, $Version, $OutDir, $SkipPrecheck)

try {
    if ($PackageProfile -eq "client-setup") {
        Write-Log "注意: client-setup だけを作ります。Python のない配布先には standalone が必要です。"
    }
    if ($SkipPrecheck) {
        Write-Log "注意: -SkipPrecheck のため、テストを省略します。出荷には使わないでください。"
    }

    $python = Resolve-Python -Explicit $PythonExe -EdgeAiHome $SourceDir
    Write-Log ("Python: {0}" -f $python.Exe)

    $needRuntime = $PackageProfile -ne "client-setup"
    $runtimeSource = ""
    $hostPython = ""
    if (-not $needRuntime) {
        Write-Log "runtime: SKIP（client-setup だけを作る）"
    } elseif (-not [string]::IsNullOrWhiteSpace($ClientSetupZip)) {
        if (-not (Test-Path $ClientSetupZip)) { throw "client-setup zip がありません: $ClientSetupZip" }
        $runtimeSource = "zip"
        Write-Log "runtime の供給元: client-setup zip"
    } else {
        $sourcePython = ""
        if (-not [string]::IsNullOrWhiteSpace($SourceDir)) {
            $sourcePython = Join-Path $SourceDir "bin\python\python\python.exe"
        }
        if (-not [string]::IsNullOrWhiteSpace($sourcePython) -and (Test-Path $sourcePython)) {
            $runtimeSource = "dir"
            Write-Log "runtime の供給元: インストール済み client-setup"
        } else {
            $hostPython = $python.Exe
            if ($python.Args.Count -gt 0) {
                $resolved = & $python.Exe @($python.Args) -c "import sys; print(sys.executable)" 2>$null
                if ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace($resolved)) {
                    $hostPython = ([string]$resolved).Trim()
                }
            }
            $runtimeSource = "host"
            Write-Log ("runtime の供給元: ビルド機の Python（{0}）" -f $hostPython)
            Write-Log "注意: pywin32 が無い場合は、作業用の複製にだけ入れます。ビルド機の Python 環境は変更しません。"
        }
    }

    $RuntimeDir = Join-Path $Root "build\runtime"
    $env:PYTHONPATH = Join-Path $Root "src"
    Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
    $env:PYTHONNOUSERSITE = "1"
    $env:PYTHONUTF8 = "1"

    if ($needRuntime) {
        Invoke-Step "runtime の作成" {
            $runtimeArgs = @((Join-Path $Root "scripts\build_runtime.py"), "--out", $RuntimeDir)
            if ($runtimeSource -eq "zip") {
                $runtimeArgs += @("--client-setup-zip", $ClientSetupZip)
            } elseif ($runtimeSource -eq "dir") {
                $runtimeArgs += @("--source-dir", (Join-Path $SourceDir "bin\python\python"))
            } else {
                $runtimeArgs += @("--from-python", $hostPython)
                $runtimeArgs += @("--staging-dir", (Join-Path $Root "build\runtime-src"))
                if (-not [string]::IsNullOrWhiteSpace($Pywin32Wheel)) {
                    $runtimeArgs += @("--pywin32-wheel", $Pywin32Wheel)
                }
            }
            Invoke-Python -Python $python -Arguments $runtimeArgs
        }
    }

    Invoke-Step "パッケージの作成" {
        $packageArgs = @(
            (Join-Path $Root "scripts\package.py"),
            "--profile", $PackageProfile,
            "--runtime-dir", $RuntimeDir,
            "--out-dir", $OutDir,
            "--version", $Version
        )
        if (-not [string]::IsNullOrWhiteSpace($StageDir)) {
            $packageArgs += @("--stage-dir", $StageDir)
        }
        if (-not [string]::IsNullOrWhiteSpace($NotesFile)) {
            $packageArgs += @("--notes-file", $NotesFile)
        }
        if ($Critical) { $packageArgs += "--critical" }
        if ($SkipPrecheck) { $packageArgs += "--skip-tests" }
        if ($SkipRetrospective) { $packageArgs += "--skip-retrospective" }
        Invoke-Python -Python $python -Arguments $packageArgs
    }

    Invoke-Step "成果物の検査" {
        $latestPath = Join-Path $OutDir "latest.json"
        if (-not (Test-Path $latestPath)) { throw "latest.json がありません: $latestPath" }
        $latest = Get-Content $latestPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ([string]$latest.version -ne $Version) {
            throw ("latest.json の版数が一致しません: " + $latest.version + " != " + $Version)
        }
        $targets = if ($PackageProfile -eq "all") { @("client-setup", "standalone") } else { @($PackageProfile) }
        foreach ($name in $targets) {
            $record = $latest.profiles.PSObject.Properties[$name].Value
            if ($null -eq $record) { throw ("latest.json に " + $name + " がありません") }
            $zipPath = Join-Path $OutDir ([string]$record.archive)
            if (-not (Test-Path $zipPath)) { throw ("zip がありません: " + $zipPath) }
            $actual = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLower()
            $expected = ([string]$record.sha256).ToLower()
            if ($actual -ne $expected) {
                throw ("SHA-256 が一致しません: " + $zipPath)
            }
            $sizeMb = [math]::Round((Get-Item $zipPath).Length / 1MB, 1)
            Write-Log ("合格: " + $name + " " + $zipPath + "（" + $sizeMb + " MB / " + $actual + "）")
        }
    }

    $Elapsed = (Get-Date) - $Started
    Write-Log "---- 手順ごとの所要 ----"
    foreach ($key in $script:StepTimes.Keys) {
        Write-Log ("所要: " + $key + " " + (Format-Elapsed $script:StepTimes[$key]))
    }
    Write-Log ("完了: 合計 " + (Format-Elapsed $Elapsed))
    Write-Log "次: dist の zip、.sha256、latest.json を共有フォルダへ置く。"
} catch {
    Write-Log ("NG: " + $_.Exception.Message)
    throw
} finally {
    $script:LogLines | Set-Content -Path $LogPath -Encoding UTF8
    Write-Host ("記録: " + $LogPath)
}
