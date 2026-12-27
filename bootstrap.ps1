# SPDX-License-Identifier: GPL-3.0-or-later
# Windows PowerShell 5.1 reads this file as UTF-8 with a BOM.
$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$runtime = Join-Path $project '.runtime'
$venv = Join-Path $project '.venv'
$guiPython = Join-Path $venv 'Scripts\pythonw.exe'
$pythonRelease = '3.13.16'
$installerHash = 'fb4f9f5d438b2396da0086dc70b935c530cb578e37adc6d354f7ad2037fee83b'
# The launcher always uses the x64 build of Python, also on Windows on ARM.
# pymobiledevice3 depends on lzfse and pylzss (through pyimg4), which publish
# win_amd64 wheels but no win_arm64 wheels. The x64 build runs under Windows'
# x64 emulation and every dependency installs from a prebuilt wheel, so no
# C compiler is needed on Intel or ARM machines.
$installerUrl = "https://www.python.org/ftp/python/$pythonRelease/python-$pythonRelease-amd64.exe"

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

function Test-Arm64 {
    try {
        $cpu = Get-CimInstance -ClassName Win32_Processor -ErrorAction Stop | Select-Object -First 1
        return $cpu.Architecture -eq 12
    } catch {
        return $env:PROCESSOR_IDENTIFIER -match 'ARM'
    }
}

if (-not [Environment]::Is64BitOperatingSystem) {
    [void][Windows.Forms.MessageBox]::Show('iOSパネルは64ビット版のWindowsでのみ動作します。', 'iOSパネルの起動エラー')
    return
}

$isArm64 = Test-Arm64

function Start-Panel {
    $startCode = '"import sys;sys.path.insert(0,chr(46));from ios_panel.app import launch;launch()"'
    Start-Process -FilePath $guiPython -ArgumentList '-I','-c',$startCode -WorkingDirectory $project -WindowStyle Hidden
}

function Test-Python([string] $candidate) {
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) { return $false }
    if ($candidate -match '\\Microsoft\\WindowsApps\\python[^\\]*\.exe$') { return $false }
    try {
        # Only the x64 build is accepted (see the note at the top of this file).
        # platform.machine() reports the CPU of the PC ("ARM64" even for an emulated
        # x64 Python), so sysconfig.get_platform() is used to test the build itself.
        $probe = '"import sys,tkinter,venv,struct,sysconfig; r=tkinter.Tcl(); assert (3, 11) <= sys.version_info[:2] <= (3, 14) and struct.calcsize(chr(80)) == 8 and sysconfig.get_platform().endswith(chr(97)+chr(109)+chr(100)+chr(54)+chr(52))"'
        $process = Start-Process -FilePath $candidate -ArgumentList '-I','-c',$probe -WindowStyle Hidden -Wait -PassThru
        return $process.ExitCode -eq 0
    } catch { return $false }
}

function Find-Python {
    $candidates = @((Join-Path $runtime 'python.exe'))
    $registry = Get-ItemProperty 'HKCU:\SOFTWARE\Python\PythonCore\*\InstallPath',
        'HKLM:\SOFTWARE\Python\PythonCore\*\InstallPath' -ErrorAction SilentlyContinue
    $candidates += @($registry | ForEach-Object {
        if ($_.ExecutablePath) { $_.ExecutablePath }
        elseif ($_.'(default)') { Join-Path $_.'(default)' 'python.exe' }
    })
    $launcher = Join-Path $env:WINDIR 'py.exe'
    if (Test-Path -LiteralPath $launcher) {
        try {
            foreach ($line in @(& $launcher -0p 2>$null)) {
                if ($line -match '([A-Za-z]:\\.*python\.exe)\s*$') { $candidates += $Matches[1] }
            }
        } catch { }
    }
    foreach ($root in @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), $env:ProgramFiles)) {
        $candidates += @(Get-ChildItem -Path $root -Filter 'python.exe' -Recurse -Depth 2 -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    }
    $candidates += @(Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Python $candidate)) { return $candidate }
    }
    return $null
}

function New-PanelEnvironment([string] $basePython) {
    if (Test-Path -LiteralPath $venv) {
        # Rebuild from scratch: packages built for another Python (for example an
        # ARM64 Python) must not be reused by the x64 environment.
        Remove-Item -LiteralPath $venv -Recurse -Force
    }
    $process = Start-Process -FilePath $basePython -ArgumentList '-I','-m','venv',('"{0}"' -f $venv) -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $guiPython)) {
        throw "アプリ専用のPython環境を作成できませんでした。終了コード $($process.ExitCode)"
    }
}

try {
    if (Test-Path -LiteralPath $guiPython) {
        $envPython = Join-Path $venv 'Scripts\python.exe'
        if (Test-Python $envPython) {
            Start-Panel
            return
        }
    }
    $existing = Find-Python
    if ($existing) {
        New-PanelEnvironment $existing
        Start-Panel
        return
    }

    $window = [Windows.Forms.Form]::new()
    $window.Text = 'iOSパネル · 初回セットアップ'
    $window.Font = [Drawing.Font]::new('Yu Gothic UI', 10)
    $window.ClientSize = [Drawing.Size]::new(544, 204)
    $window.StartPosition = 'CenterScreen'
    $window.FormBorderStyle = 'FixedDialog'
    $window.MaximizeBox = $false
    $text = [Windows.Forms.Label]::new()
    $text.SetBounds(20, 22, 508, 92)
    $archLine = ''
    if ($isArm64) { $archLine = [Environment]::NewLine + 'このPCは Windows on ARM のため、x64版のPythonを準備します。' }
    $text.Text = 'iOSパネルで使うPythonを準備します。' + [Environment]::NewLine +
        'Python公式サイトから取得し、このフォルダにアプリ専用の環境を作ります。インターネット接続が必要です。' + $archLine
    $window.Controls.Add($text)
    $button = [Windows.Forms.Button]::new()
    $button.SetBounds(20, 137, 192, 38)
    $button.Text = 'Pythonをセットアップ'
    $window.Controls.Add($button)
    $window.AcceptButton = $button
    $button.Add_Click({
        $button.Enabled = $false
        $tempInstaller = Join-Path ([IO.Path]::GetTempPath()) ("ios-panel-" + [guid]::NewGuid().ToString('N') + '.exe')
        try {
            $text.Text = '公式インストーラーを取得しています…'
            $window.Refresh()
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $url = $installerUrl
            $client = [Net.WebClient]::new()
            try {
                $download = $client.DownloadFileTaskAsync([Uri]$url, $tempInstaller)
                while (-not $download.IsCompleted) {
                    [Windows.Forms.Application]::DoEvents()
                    Start-Sleep -Milliseconds 80
                }
                $download.GetAwaiter().GetResult()
            } finally { $client.Dispose() }
            if ((Get-FileHash -Algorithm SHA256 -LiteralPath $tempInstaller).Hash -ne $installerHash) {
                throw '公式インストーラーのSHA-256が一致しません。'
            }
            $text.Text = 'アプリ専用のPythonをセットアップしています…'
            $window.Refresh()
            $argsList = @('/quiet', 'InstallAllUsers=0', ('TargetDir="{0}"' -f $runtime), 'Include_launcher=0',
                'Include_tcltk=1', 'Include_pip=1', 'Include_test=0', 'Include_dev=0', 'Include_doc=0',
                'AssociateFiles=0', 'PrependPath=0', 'Shortcuts=0')
            $process = Start-Process -FilePath $tempInstaller -ArgumentList $argsList -WindowStyle Hidden -PassThru
            while (-not $process.HasExited) {
                [Windows.Forms.Application]::DoEvents()
                Start-Sleep -Milliseconds 100
            }
            $basePython = Join-Path $runtime 'python.exe'
            if ($process.ExitCode -ne 0 -or -not (Test-Python $basePython)) {
                throw "Pythonをセットアップできませんでした。終了コード $($process.ExitCode)"
            }
            New-PanelEnvironment $basePython
            Start-Panel
            $button.Enabled = $true
            $window.Close()
        } catch {
            $text.Text = 'セットアップに失敗しました。接続を確認して再試行できます。' +
                [Environment]::NewLine + $_.Exception.Message
            $button.Enabled = $true
        } finally {
            if (Test-Path -LiteralPath $tempInstaller) { Remove-Item -LiteralPath $tempInstaller -Force -ErrorAction SilentlyContinue }
        }
    })
    $window.Add_FormClosing({ param($sender, $eventArgs) if (-not $button.Enabled) { $eventArgs.Cancel = $true } })
    [void]$window.ShowDialog()
} catch {
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'iOSパネルの起動エラー')
}
