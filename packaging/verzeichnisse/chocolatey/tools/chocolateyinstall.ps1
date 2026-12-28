$ErrorActionPreference = 'Stop'
$angaben = @{
  packageName    = 'tropfen'
  fileType       = 'msi'
  url            = '{{URL}}/Tropfen-{{VERSION}}-windows-x86.msi'
  checksum       = '{{SHA:windows-x86.msi}}'
  checksumType   = 'sha256'
  url64bit       = '{{URL}}/Tropfen-{{VERSION}}-windows-x64.msi'
  checksum64     = '{{SHA:windows-x64.msi}}'
  checksumType64 = 'sha256'
  softwareName   = 'Tropfen*'
  silentArgs     = '/qn /norestart'
  validExitCodes = @(0, 3010, 1641)
}
Install-ChocolateyPackage @angaben
