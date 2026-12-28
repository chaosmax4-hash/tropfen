$ErrorActionPreference = 'Stop'
$schluessel = Get-UninstallRegistryKey -SoftwareName 'Tropfen*'
foreach ($k in $schluessel) {
  Uninstall-ChocolateyPackage -PackageName 'tropfen' -FileType 'msi' -SilentArgs "$($k.PSChildName) /qn /norestart" -ValidExitCodes @(0, 3010, 1605, 1614, 1641) -File ''
}
