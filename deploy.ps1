param(
  [Parameter(Mandatory = $true)]
  [Alias("Host")]
  [string]$ConsoleHost,
  [string]$Password = "",
  [string]$HostKey = "",
  [string]$User = "root",
  [string]$PortsDir = "/storage/roms/ports"
)
$ErrorActionPreference = "Stop"
$plink = "C:\Program Files\PuTTY\plink.exe"
$pscp = "C:\Program Files\PuTTY\pscp.exe"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

if ([string]::IsNullOrEmpty($Password)) {
  $secure = Read-Host -AsSecureString "Password for $User@$ConsoleHost"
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

& python "$root\tools\build_release.py"
if ($LASTEXITCODE) { exit $LASTEXITCODE }

$target = "$User@$ConsoleHost"
& $plink -ssh @puttyArgs -pw $Password $target "mkdir -p '$PortsDir/r36s-padlink' && rm -rf '$PortsDir/r36s-padlink/padlink' '$PortsDir/r36s-padlink/common'"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $pscp @puttyArgs -pw $Password -r "$root\dist-release\ports\r36s-padlink" "$root\dist-release\ports\R36S Pad Link.sh" "${target}:$PortsDir/"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $plink -ssh @puttyArgs -pw $Password $target "chmod 755 '$PortsDir/R36S Pad Link.sh' 2>/dev/null; true"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Write-Host "Deployed R36S Pad Link to $ConsoleHost"
