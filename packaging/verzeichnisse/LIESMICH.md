# Package directories – files ready to submit

`python3 packaging/pakete.py verzeichnisse <folder with the finished packages>` fills in version and checksums (from `SHA256SUMS.txt`) and
writes the result to `<folder>/Verzeichnisse`. Nothing is uploaded; every directory needs its own account.

| Directory | What to do |
|---|---|
| winget (Windows) | pull request with the three files to `microsoft/winget-pkgs`, folder `manifests/c/chaosmax4-hash/Tropfen/<version>` |
| Scoop (Windows) | pull request with `tropfen.json` to `ScoopInstaller/Extras`, folder `bucket` |
| Chocolatey (Windows) | `choco pack`, then `choco push` with your API key |
| AUR (Arch Linux) | push `PKGBUILD` and `.SRCINFO` to `ssh://aur@aur.archlinux.org/tropfen-bin.git` |
| Debian, Ubuntu, Mint | nothing: the `.deb` is part of the release |
| F-Droid (Android) | see `packaging/fdroid` |
| Obtainium (Android) | nothing: enter the address of this repository in the app, it takes the APK from the release |
