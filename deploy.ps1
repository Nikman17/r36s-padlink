param(
  [Parameter(Mandatory = $true)]
  [Alias("Host")]
  [string]$ConsoleHost,
  [string]$Password = "",
  [string]$HostKey = ""
)
$ErrorActionPreference = "Stop"
$plink = "C:\Program Files\PuTTY\plink.exe"
$pscp = "C:\Program Files\PuTTY\pscp.exe"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$tmp = "/tmp/padlink-deploy"

if ([string]::IsNullOrEmpty($Password)) {
  $secure = Read-Host -AsSecureString "Password for root@$ConsoleHost"
  $ptr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
  try {
    $Password = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
  } finally {
    [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
  }
}

$puttyArgs = @()
if (-not [string]::IsNullOrEmpty($HostKey)) {
  $puttyArgs += @("-batch", "-hostkey", $HostKey)
}

& $plink -ssh @puttyArgs -pw $Password "root@$ConsoleHost" "rm -rf $tmp && mkdir -p $tmp/pc"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $pscp @puttyArgs -pw $Password -r "$root\console" "$root\common" "root@${ConsoleHost}:$tmp/"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $pscp @puttyArgs -pw $Password "$root\pc\PadLinkReceiver.exe" "$root\pc\padlink_receiver.py" "root@${ConsoleHost}:$tmp/pc/"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $plink -ssh @puttyArgs -pw $Password "root@$ConsoleHost" "chmod +x '$tmp/console/install.sh' && sh '$tmp/console/install.sh'"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Write-Host "Deployed R36S Pad Link to $ConsoleHost"
