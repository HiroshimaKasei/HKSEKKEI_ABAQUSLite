<#
.SYNOPSIS
  Install or repair Abaqus-Lite in this folder. Safe to run again: finished steps are skipped.

.DESCRIPTION
  1. Checks Windows, .NET Framework, disk space and write access, and that Abaqus-Lite is closed.
  2. Python 3.11 in .local\python, used only by Abaqus-Lite (an installed Python is not touched).
  3. .venv with the pinned packages of requirements.lock.txt.
  4. Node.js in .local\node when no suitable one is installed, then the web UI.
  5. Microsoft Edge WebView2 Runtime when Windows does not have it.
  6. Abaqus-Lite.exe and its desktop shortcut.
  7. Looks for Abaqus and reports the result. Abaqus is licensed software and is never installed here.
  8. Opens the Abaqus-Lite window on temporary data, tests it and closes it.

  Downloads are checked against the SHA-256 values below, or the Microsoft signature (WebView2).

.PARAMETER Python
  Use this python.exe (3.11 to 3.13, 64-bit) as the base of .venv instead of the private one.
.PARAMETER PrivateNode
  Use the private Node.js even when a suitable one is installed.
.PARAMETER NoShortcut
  Do not build Abaqus-Lite.exe or place the desktop shortcut.
.PARAMETER NoCheck
  Do not open the window at the end (for a session without a desktop).
.PARAMETER Language
  ja or en for the messages. Default: the Windows display language.
#>
[CmdletBinding()]
param(
    [string]$Python,
    [switch]$PrivateNode,
    [switch]$NoShortcut,
    [switch]$NoCheck,
    [ValidateSet('', 'ja', 'en')][string]$Language = ''
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # The progress bar makes PowerShell 5.1 downloads very slow.

# Pinned downloads. To update one, change its URL and SHA-256 together.
$PythonVersion = '3.11.18'
$PythonUrl = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.11.18%2B20261211-x86_64-pc-windows-msvc-install_only_stripped.tar.gz'
$PythonSha256 = '75454ad2bff6ccd362b42fef35fce26edcd49716d8df47fb68ef0161c579da91'
$NodeVersion = '24.24.0'
$NodeUrl = 'https://nodejs.org/dist/v24.24.0/node-v24.24.0-win-x64.zip'
$NodeSha256 = '97cde0e6f2bfc44422cdb37ea507ca06f257b8bd70852ee532d44684e46561fc'
$WebView2Url = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703'
$WebView2Client = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'

$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$State = Join-Path $Root '.local'
$Web = Join-Path $Root 'apps\web'
$Venv = Join-Path $Root '.venv'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
$Japanese = $(if ($Language) { $Language } else { (Get-UICulture).TwoLetterISOLanguageName }) -eq 'ja'
$Warnings = New-Object System.Collections.Generic.List[string]
$StepNumber = 0

function T([string]$Ja, [string]$En) { if ($Japanese) { $Ja } else { $En } }
function Write-Step([string]$Text) {
    $script:StepNumber++
    Write-Host ''
    Write-Host "[$StepNumber/8] $Text" -ForegroundColor Cyan
}
function Write-Ok([string]$Text) { Write-Host "  OK  $Text" -ForegroundColor Green }
function Add-Warning([string]$Text) { $Warnings.Add($Text); Write-Host "  !   $Text" -ForegroundColor Yellow }

function Invoke-Tool([string]$Exe, [string[]]$Arguments, [string]$Folder = $Root) {
    # PowerShell 5.1 turns stderr lines of a native program into errors; only the exit code counts.
    Push-Location $Folder
    $ErrorActionPreference = 'Continue'
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object {
            # An empty stderr line has no text of its own.
            $line = if ($_ -is [Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" }
            if ($line.Trim() -and $line -ne 'System.Management.Automation.RemoteException') { Write-Host "      $line" }
        }
        $code = $LASTEXITCODE
    }
    finally { Pop-Location }
    if ($code -ne 0) {
        throw (T "$Exe が失敗しました（終了コード $code）。上の表示を確認してください。" "$Exe failed (exit code $code). See the output above.")
    }
}

function Get-ToolOutput([string]$Exe, [string[]]$Arguments) {
    # First output line, or $null when the program is missing or fails.
    $ErrorActionPreference = 'Continue'
    # Not `| Select-Object -First 1`: it stops the program early and spoils its exit code.
    try { $lines = @(& $Exe @Arguments 2>$null); if ($LASTEXITCODE -eq 0 -and $lines) { return "$($lines[0])".Trim() } } catch { }
    return $null
}

function Get-Download([string]$Url, [string]$File, [string]$Sha256) {
    if ($Sha256 -and (Test-Path -LiteralPath $File) -and
        (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -eq $Sha256) { return }
    Write-Host "      $Url"
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $client = New-Object Net.WebClient
    if ($client.Proxy) { $client.Proxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials }
    $part = "$File.part"
    for ($try = 1; ; $try++) {
        try { $client.DownloadFile($Url, $part); break }
        catch {
            if ($try -ge 3) {
                throw (T "ダウンロードできませんでした：$Url`n$($_.Exception.Message)`nインターネット接続とプロキシを確認し、もう一度実行してください。" `
                         "Could not download $Url`n$($_.Exception.Message)`nCheck the internet connection and proxy, then run this file again.")
            }
            Start-Sleep -Seconds (3 * $try)
        }
    }
    if ($Sha256 -and (Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $Sha256) {
        Remove-Item -LiteralPath $part -Force
        throw (T "ダウンロードしたファイルが想定と異なるため使用しません：$Url" "The downloaded file does not match its expected checksum and was not used: $Url")
    }
    Move-Item -LiteralPath $part -Destination $File -Force
}

function Expand-Into([string]$Archive, [string]$Inner, [string]$Target) {
    # Unpack beside the target and rename last, so an interrupted run leaves no half-filled folder.
    $work = "$Target.new"
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    New-Item -ItemType Directory -Path $work | Out-Null
    Invoke-Tool (Join-Path $env:SystemRoot 'System32\tar.exe') @('-xf', $Archive, '-C', $work)
    if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
    Move-Item -LiteralPath (Join-Path $work $Inner) -Destination $Target
    Remove-Item -LiteralPath $work -Recurse -Force
}

function Get-WebView2Version {
    foreach ($key in "HKLM:\SOFTWARE\WOW6432Node\$WebView2Client", "HKLM:\SOFTWARE\$WebView2Client", "HKCU:\SOFTWARE\$WebView2Client") {
        $version = (Get-ItemProperty -Path $key -ErrorAction SilentlyContinue).pv
        if ($version -and $version -ne '0.0.0.0') { return $version }
    }
    return $null
}

function Test-BasePython([string]$Exe) {
    # 3.11 to 3.13, 64-bit, with the parts the workbench uses (tkinter: file and folder dialogs).
    return Get-ToolOutput $Exe @('-I', '-c',
        'import sys, struct, venv, ssl, sqlite3, tkinter; assert (3,11) <= sys.version_info[:2] < (3,14) and struct.calcsize(chr(80)) == 8; tkinter.Tcl(); print(sys.version.split()[0])')
}

function Get-InputHash([string[]]$Files) {
    return (($Files | ForEach-Object { (Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash }) -join '-')
}

function Install-AbaqusLite {
    Write-Host (T "Abaqus-Lite をインストールします：$Root" "Installing Abaqus-Lite in $Root")
    Write-Host (T '初回は合計で約 1 GB の空き容量とインターネット接続が必要です。' 'The first run needs about 1 GB of disk space and an internet connection.')

    # 1 ----------------------------------------------------------------------------------------
    Write-Step (T 'この PC を確認しています' 'Checking this PC')
    $os = [Environment]::OSVersion.Version
    if (-not [Environment]::Is64BitOperatingSystem -or $os.Major -lt 10 -or $os.Build -lt 17763) {
        throw (T '64 ビット版の Windows 10（1809 以降）または Windows 11 が必要です。' '64-bit Windows 10 (1809 or later) or Windows 11 is required.')
    }
    $net = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue).Release
    if (-not $net -or $net -lt 528040) {
        throw (T '.NET Framework 4.8 が必要です。Windows Update を実行するか、Microsoft のサイトから入手してからもう一度実行してください。' `
                 '.NET Framework 4.8 is required. Run Windows Update, or get it from Microsoft, then run this file again.')
    }
    try {
        # Windows Security "Controlled folder access" reports a blocked folder as "not found".
        New-Item -ItemType Directory -Path $State -Force -ErrorAction Stop | Out-Null
        $probe = Join-Path $State ('write-test-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $probe -ErrorAction Stop | Out-Null
        Remove-Item -LiteralPath $probe -Force
    } catch {
        throw (T "このフォルダーに書き込めません：$Root`n$($_.Exception.Message)`nC:\Abaqus-Lite など、書き込みできる場所（Program Files 以外）へフォルダーを移してください。Windows セキュリティの「コントロールされたフォルダー アクセス」も確認してください。" `
                 "This folder cannot be written to: $Root`n$($_.Exception.Message)`nMove the folder somewhere you can write, such as C:\Abaqus-Lite (not Program Files). Also check 'Controlled folder access' in Windows Security.")
    }
    if ($Root.Length -gt 100) {
        Add-Warning (T 'フォルダーのパスが長いため失敗することがあります。C:\Abaqus-Lite のような短い場所をお勧めします。' 'This folder has a long path, which can make packages fail. A short one such as C:\Abaqus-Lite is safer.')
    }
    $installed = (Test-Path -LiteralPath $VenvPython) -and (Test-Path -LiteralPath (Join-Path $Web 'node_modules'))
    $free = try { (New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Root))).AvailableFreeSpace / 1GB } catch { $null }
    if (-not $installed -and $null -ne $free -and $free -lt 2) {
        throw (T ('空き容量が足りません（{0:N1} GB）。2 GB 以上必要です。' -f $free) ('Not enough disk space ({0:N1} GB free, 2 GB needed).' -f $free))
    }
    # Packages in use cannot be replaced, and a running analysis must not be disturbed.
    $running = try { Invoke-RestMethod 'http://127.0.0.1:8765/api/health' -TimeoutSec 3 } catch { $null }
    if ($running.product -eq 'Abaqus QOL') {
        $stopped = $false
        if (Test-Path -LiteralPath $VenvPython) {
            $ErrorActionPreference = 'Continue'
            & $VenvPython (Join-Path $Root 'scripts\serve.py') --stop 2>&1 | ForEach-Object { Write-Host "      $_" }
            $stopped = $LASTEXITCODE -eq 0
            $ErrorActionPreference = 'Stop'
        }
        if (-not $stopped) {
            throw (T 'Abaqus-Lite が動作中です。解析の終了を待ってウィンドウを閉じ、もう一度実行してください。何も停止していません。' `
                     'Abaqus-Lite is running. Wait for its analyses to finish, close its window, then run this file again. Nothing was stopped.')
        }
    }
    Write-Ok ("Windows {0}, .NET Framework 4.8+" -f $os)

    # 2 ----------------------------------------------------------------------------------------
    Write-Step (T 'Python を準備しています' 'Preparing Python')
    $base = $Python
    if ($base) {
        $version = Test-BasePython $base
        if (-not $version) { throw (T "指定した Python は使えません（3.11～3.13、64 ビット、tkinter 付きが必要）：$base" "This Python cannot be used (3.11 to 3.13, 64-bit, with tkinter is needed): $base") }
    } else {
        $base = Join-Path $State 'python\python.exe'
        $version = Test-BasePython $base
        if ($version -ne $PythonVersion) {
            $archive = Join-Path $State 'python.tar.gz'
            Get-Download $PythonUrl $archive $PythonSha256
            Expand-Into $archive 'python' (Join-Path $State 'python')
            Remove-Item -LiteralPath $archive -Force
            $version = Test-BasePython $base
            if (-not $version) { throw (T "展開した Python が起動しません：$base`nウイルス対策ソフトのブロックを確認してください。" "The unpacked Python does not start: $base`nCheck whether antivirus software blocked it.") }
        }
    }
    Write-Ok "Python $version  $base"

    # 3 ----------------------------------------------------------------------------------------
    Write-Step (T 'Python パッケージをインストールしています' 'Installing the Python packages')
    $lock = Join-Path $Root 'requirements.lock.txt'
    $stamp = Join-Path $Venv 'abaqus-lite-install.txt'
    # An environment breaks when the folder is moved or its Python is removed.
    $usable = (Test-Path -LiteralPath $VenvPython) -and (Test-BasePython $VenvPython) -and
        (Get-ToolOutput $VenvPython @('-c', "import os, sys; print(os.path.normcase(os.path.realpath(sys.prefix)) == os.path.normcase(os.path.realpath(sys.argv[1])))", $Venv)) -eq 'True'
    if (-not $usable) {
        if (Test-Path -LiteralPath $Venv) { Write-Host (T '      使えない .venv を作り直します。' '      Rebuilding an unusable .venv.') }
        Invoke-Tool $base @('-m', 'venv', '--clear', $Venv)
    }
    $want = Get-InputHash @($lock)
    $imports = 'import fastapi, uvicorn, pydantic, ezdxf, gmsh, numpy, shapely, psutil, httpx, multipart, webview, clr; print(1)'
    $have = if (Test-Path -LiteralPath $stamp) { (Get-Content -LiteralPath $stamp -Raw).Trim() } else { '' }
    if ($have -ne $want -or -not (Get-ToolOutput $VenvPython @('-c', $imports))) {
        Invoke-Tool $VenvPython @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-warn-script-location', '-q', '-r', $lock)
        if (-not (Get-ToolOutput $VenvPython @('-c', $imports))) {
            Invoke-Tool $VenvPython @('-c', $imports)   # Show why.
        }
        Set-Content -LiteralPath $stamp -Value $want -Encoding Ascii
    }
    Remove-Item -LiteralPath (Join-Path $State 'refresh-python-dependencies') -Force -ErrorAction SilentlyContinue
    Write-Ok 'requirements.lock.txt'

    # 4 ----------------------------------------------------------------------------------------
    Write-Step (T '画面（Web UI）を準備しています' 'Preparing the web UI')
    $node = $null
    if (-not $PrivateNode -and (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
        $found = Get-ToolOutput 'node.exe' @('--version')
        if ($found -match '^v(\d+)\.' -and [int]$Matches[1] -ge 22) { $node = "Node.js $found" }
    }
    $localNode = Join-Path $State 'node'
    if (-not $node -or (Test-Path -LiteralPath $localNode)) {
        if ((Get-ToolOutput (Join-Path $localNode 'node.exe') @('--version')) -ne "v$NodeVersion") {
            $archive = Join-Path $State 'node.zip'
            Get-Download $NodeUrl $archive $NodeSha256
            Expand-Into $archive "node-v$NodeVersion-win-x64" $localNode
            Remove-Item -LiteralPath $archive -Force
        }
        $node = "Node.js v$NodeVersion  $localNode"
    }
    Write-Ok $node
    $lockFile = Join-Path $Web 'package-lock.json'
    $nodeStamp = Join-Path $Web 'node_modules\.abaqus-lite-install'
    $haveNode = if (Test-Path -LiteralPath $nodeStamp) { (Get-Content -LiteralPath $nodeStamp -Raw).Trim() } else { '' }
    if (-not (Test-Path -LiteralPath (Join-Path $Web 'node_modules\vite')) -or ($haveNode -and $haveNode -ne (Get-InputHash @($lockFile)))) {
        New-Item -ItemType File -Path (Join-Path $State 'refresh-web-dependencies') -Force | Out-Null
    }
    # serve.py runs npm ci and the build only when they are needed, as it does after an update.
    Invoke-Tool $VenvPython @((Join-Path $Root 'scripts\serve.py'), '--prepare')
    if (Test-Path -LiteralPath (Join-Path $Web 'node_modules')) {
        Set-Content -LiteralPath $nodeStamp -Value (Get-InputHash @($lockFile)) -Encoding Ascii
    }
    Write-Ok 'apps\web\dist'

    # 5 ----------------------------------------------------------------------------------------
    Write-Step (T 'ウィンドウ表示に使う WebView2 を確認しています' 'Checking WebView2, which draws the window')
    $webview = Get-WebView2Version
    if (-not $webview) {
        $setup = Join-Path $State 'MicrosoftEdgeWebview2Setup.exe'
        Get-Download $WebView2Url $setup ''
        $signature = Get-AuthenticodeSignature -LiteralPath $setup
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
            Remove-Item -LiteralPath $setup -Force
            throw (T 'WebView2 のインストーラーに Microsoft の有効な署名がないため使用しません。' 'The WebView2 installer has no valid Microsoft signature and was not used.')
        }
        $process = Start-Process -FilePath $setup -ArgumentList '/silent', '/install' -Wait -PassThru
        Remove-Item -LiteralPath $setup -Force -ErrorAction SilentlyContinue
        $webview = Get-WebView2Version
        if (-not $webview) {
            throw (T "WebView2 をインストールできませんでした（コード $($process.ExitCode)）。https://developer.microsoft.com/microsoft-edge/webview2/ から「エバーグリーン スタンドアロン インストーラー（x64）」を入れて、もう一度実行してください。" `
                     "WebView2 could not be installed (code $($process.ExitCode)). Install the Evergreen Standalone Installer (x64) from https://developer.microsoft.com/microsoft-edge/webview2/ and run this file again.")
        }
    }
    Write-Ok "WebView2 $webview"

    # 6 ----------------------------------------------------------------------------------------
    Write-Step (T 'デスクトップのショートカットを作成しています' 'Creating the desktop shortcut')
    if ($NoShortcut) { Write-Host (T '      省略しました。' '      Skipped.') }
    else {
        Invoke-Tool $env:ComSpec @('/d', '/c', '.\create-abaqus-lite-shortcut.cmd')
        Write-Ok (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Abaqus-Lite.lnk')
    }

    # 7 ----------------------------------------------------------------------------------------
    Write-Step (T 'Abaqus を探しています' 'Looking for Abaqus')
    # The same search as the workbench: environment variable, Settings, then the usual places.
    $abaqus = Get-ToolOutput $VenvPython @('-c',
        "import sys; sys.path.insert(0, sys.argv[1]); from integrations.abaqus.launcher import resolve_launcher; found = resolve_launcher(); print(found['path'], '-', found['source'])", $Root)
    if ($abaqus) { Write-Ok $abaqus }
    else {
        Add-Warning (T 'Abaqus が見つかりません。モデル作成とメッシュ生成はできますが、解析は実行できません。Abaqus/Standard は販売元の手順でインストールしてください。標準以外の場所にある場合は「設定」で起動ファイルを指定します。' `
                       'Abaqus was not found. You can build and mesh models, but not run analyses. Install Abaqus/Standard with its own installer. If it is in an unusual place, choose its launcher in Settings.')
    }
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
        Add-Warning (T 'Git が見つかりません。Abaqus-Lite は使えますが、起動時の自動更新は行われません（https://git-scm.com/）。' 'Git was not found. Abaqus-Lite works, but does not update itself at start (https://git-scm.com/).')
    } elseif (-not (Test-Path -LiteralPath (Join-Path $Root '.git'))) {
        Add-Warning (T 'このフォルダーは git clone で作られていないため、起動時の自動更新は行われません。' 'This folder was not made with git clone, so it does not update itself at start.')
    }

    # 8 ----------------------------------------------------------------------------------------
    Write-Step (T 'ウィンドウを一度開いて動作を確認しています（自動で閉じます）' 'Opening the window once as a test (it closes by itself)')
    if ($NoCheck) { Write-Host (T '      省略しました。' '      Skipped.') }
    else {
        Invoke-Tool $VenvPython @((Join-Path $Root 'scripts\desktop.py'), '--check')
        Write-Ok (T '起動を確認しました。' 'Abaqus-Lite starts.')
    }
}

$exit = 0
$log = $null
$consoleEncoding = [Console]::OutputEncoding
# A Japanese console is cp932, npm writes UTF-8: use UTF-8 for all tools started here.
try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { }
$env:PYTHONIOENCODING = 'utf-8'
$env:npm_config_loglevel = 'error'
$env:npm_config_audit = 'false'
$env:npm_config_fund = 'false'
try {
    New-Item -ItemType Directory -Path $State -Force -ErrorAction SilentlyContinue | Out-Null
    try { Start-Transcript -Path (Join-Path $State 'install.log') -Force | Out-Null; $log = Join-Path $State 'install.log' } catch { }
    Install-AbaqusLite
    Write-Host ''
    if ($Warnings.Count) {
        Write-Host (T '確認してください：' 'Please note:') -ForegroundColor Yellow
        $Warnings | ForEach-Object { Write-Host "  - $_" -ForegroundColor Yellow }
        Write-Host ''
    }
    Write-Host (T 'インストールが完了しました。' 'Installation finished.') -ForegroundColor Green
    if (-not $NoShortcut) { Write-Host (T 'デスクトップの「Abaqus-Lite」から起動できます。' 'Start Abaqus-Lite from its desktop icon.') -ForegroundColor Green }
} catch {
    $exit = 1
    Write-Host ''
    Write-Host (T 'インストールは完了していません。' 'The installation did not finish.') -ForegroundColor Red
    Write-Host "$($_.Exception.Message)" -ForegroundColor Red
    Write-Host (T '原因を直してから、このファイルをもう一度実行してください。完了した手順は省略されます。' 'Fix the cause and run this file again. Finished steps are skipped.')
    if ($log) { Write-Host (T "ログ：$log" "Log: $log") }
} finally {
    if ($log) { try { Stop-Transcript | Out-Null } catch { } }
    try { [Console]::OutputEncoding = $consoleEncoding } catch { }
}
exit $exit
