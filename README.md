# Tropfen

[![Latest version](https://img.shields.io/github/v/release/chaosmax4-hash/tropfen?label=version)](../../releases/latest)
[![Tests](https://github.com/chaosmax4-hash/tropfen/actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Encryption for messages, files, folders and drives – on PC, phone, in Discord and in the browser.**
Tropfen turns a text into a code that only someone with the same keyring can read. Send it any way you like: as a chat
message, as a file, hidden in a photo, as sound, or live over a radio, an audio cable or a voice chat.

**[Download](../../releases/latest)** · **[Open in the browser](https://chaosmax4-hash.github.io/tropfen/)** ·
**[Try the demo](https://chaosmax4-hash.github.io/tropfen/demo.html)** · **[Questions](#frequent-questions)** ·
*[Deutsch](README.de.md)*

![Tropfen – the page “Message”](docs/bilder/app-nachricht-en.png)

---

## What can Tropfen do?

| | |
|---|---|
| **Messages** | encrypt, copy, send – paste, decrypt, read. Tropfen finds the right keyring by itself |
| **Files and folders** | any type and size, always with all three layers; name, size and date are encrypted too |
| **For several people** | one file for up to 128 keyrings; with an expiry date, a note, and its size hidden if you like. Messages can disappear by themselves or open only once |
| **Error protection** | files carry extra data, so Tropfen repairs broken places by itself – on an old USB stick or after an interrupted download |
| **Check and rescue** | tells you whether encrypted files are still intact and gets out what is not broken |
| **In parts** | big files split for Discord, email or old USB sticks; one click on any part opens them |
| **Drives and folders, like with BitLocker** | USB sticks, hard disks, single folders or container files; existing data stays (Windows, Linux). Encrypted sticks also open on phones and Macs |
| **Drive files, everywhere** | a safe in a single file (`.tlw`): create, view and change it on the PC, Mac, phone, in the browser and in Discord, without administrator rights |
| **Hidden compartment** | a second, hidden drive in the free space of an encrypted one, with its own keyring |
| **Hide in a photo** | the encrypted file is inside a picture that looks completely normal |
| **Keyrings** | one per person or group, with a fingerprint to compare; pass them on by one-time QR, device sync or file |
| **For emergencies** | split a keyring among several people, for example so that 3 of 5 can restore it; print keys on paper and read them in again from a photo; deleted ones stay in the bin for 30 days |
| **Unlock** | with a password, the user account, Windows Hello, fingerprint or a security key such as YubiKey |
| **Signature** | shows who, of all those with the same keyring, wrote something |
| **Lock from anywhere** | icon next to the clock, a key that works in every program, a tile on the phone, a shortcut in the browser |
| **Live radio** | two devices connect by sound – over a radio, a cable or a voice chat: chat, files and voice messages |
| **Sound files** | messages and small files as sound (WAV) for radios, with a channel test |
| **Discord** | plugin for BetterDiscord and Vencord: messages are encrypted and decrypted automatically |
| **Messengers in the browser** | the extension reads and writes encrypted right in the chat of WhatsApp Web, Telegram Web, Slack, Teams and others |
| **In every program, PC and phone** | copy text anywhere and press your key (PC) or tap the tile “Copied text” (Android): Tropfen reads a code right there or gives you your text as a code. In many Android apps, “Tropfen” is also in the menu above selected text |
| **Languages** | English, German, Simplified Chinese (简体中文) and Japanese (日本語) – including the whole help |

All versions understand each other: what the PC encrypts opens on the phone, in the plugin and in the browser too.

### What is available where?

| | PC app | Android app | Discord plugin | Web app | Browser extension |
|---|:-:|:-:|:-:|:-:|:-:|
| Messages, files and folders of any size, pause | yes | yes | yes | yes | yes |
| Drive files (`.tlw`) with hidden compartment: create, view, change | yes | yes | yes | yes | yes |
| Error protection, check and rescue files, hide in a photo | yes | yes | yes | yes | yes |
| Keyrings, one-time QR, device sync, pairing | yes | yes | yes | yes | yes |
| Signatures, files in parts, changing and splitting keyrings, bin | yes | yes | yes | yes | yes |
| Files for several people, expiry, note, hidden size, emergency cards | yes | yes | yes | yes | yes |
| Extra layers, locking by itself, clearing the clipboard | yes | yes | yes | yes | yes |
| Waiting after wrong passwords, log, simple view, finding the files of a keyring | yes | yes | yes | yes | yes |
| Lock from anywhere | icon and key | tile | Alt + L | Alt + L | Alt + Shift + L in any tab |
| Unlock with fingerprint, face or security key | yes (macOS and Linux: security key) | yes (Android 11 or newer) | yes | yes | yes |
| Live radio with chat, files and voice messages | yes | yes | yes | yes | yes |
| Security overview, help, four languages | yes | yes | yes | yes | yes |
| Automatic updates | yes | yes | yes (Vencord: a note) | yes | yes, through the PC app |
| Sound files (OFDM, BFSK), bits and channel test | yes | yes | yes | yes | yes |
| Reading and writing right in other programs | any program, with a key | any app, with a tile or the menu above selected text | Discord chats | “Share” (installed on Android) | Discord, other messengers, any text field |
| Your own sync server | run and use | run and use | use | use | use |
| Continuing big files after a crash | yes | yes | – | – | – |
| Leaving nothing behind on someone else’s device | travel mode (USB stick) | – | – | “Save nothing” | – |
| Opening USB sticks that were encrypted as a whole | Windows, Linux, macOS | yes | – | – | – |
| Mounting drives, folders like with BitLocker | Windows, Linux | – | – | – | – |

* **Very large files**: every version works piece by piece, so any size is fine. Browsers and Discord need as much free disk space as the
  result is large. An encrypted folder comes back there as a ZIP file; in Chrome and Edge it can also be unpacked straight into a folder.
* **Discord in the browser** (discord.com): the browser extension starts Tropfen there by itself, just like the plugin.
* **Mounting drives** needs direct access to disks. Phones, browsers, Discord and macOS do not allow that to programs; drive files open
  there inside Tropfen, and on phones and Macs so do whole encrypted USB sticks. Whole drives and USB sticks are encrypted on Windows
  and open on Linux too; container files and folders work on both. The Windows drive C: itself can only be encrypted by BitLocker.

---

## Download

Everything is under **[Releases](../../releases/latest)**.

| Platform | File | How to start |
|---|---|---|
| **Windows** 10/11 | `Tropfen-…-windows-x64.msi` or `…-windows-x64-portable.zip` | Double-click. If SmartScreen asks: “More info” → “Run anyway”. For 32-bit Windows: `…-windows-x86…` |
| **macOS** 11 or newer | `Tropfen-…-macos-arm64.zip` (Apple Silicon), `…-macos-x64.zip` (Intel, from 10.15) | Double-click the zip, move Tropfen to “Applications” and open it. The first time macOS refuses: System Settings → Privacy & Security → “Open Anyway” |
| **Linux** | `Tropfen-…-linux-x64.AppImage`, `.deb` (Debian, Ubuntu, Mint) or `.tar.gz` | AppImage: make it executable and start it. `.deb`: double-click, or `sudo apt install ./Tropfen-…deb` (Ubuntu 22.04, Debian 12, Fedora 36 or newer) |
| **Android** 7 or newer | `Tropfen-…-android.apk` (very old phones: `…-android-32bit.apk`) | Tap it on the phone and allow the installation. Tropfen updates itself; with [Obtainium](https://github.com/ImranR98/Obtainium) just enter `github.com/chaosmax4-hash/tropfen` |
| **BetterDiscord** | `TropfenDiscord_….zip` | Double-click `BD_INSTALLIEREN.bat` (Mac, Linux: `BD_INSTALLIEREN.sh`) |
| **Vencord** | `TropfenDiscord_….zip` | Double-click `VENCORD_INSTALLIEREN.bat` (Mac, Linux: `VENCORD_INSTALLIEREN.sh`) |
| **Browser** | – | [chaosmax4-hash.github.io/tropfen](https://chaosmax4-hash.github.io/tropfen/) – nothing to install, works offline once loaded |
| **Browser extension** | `Tropfen-Browser-Erweiterung-…zip` | Unzip → Chrome/Edge: Extensions → Developer mode → “Load unpacked”; Firefox 128 or newer: `about:debugging` |
| **Python** 3.9 or newer | `Tropfen_….zip` | `python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow fido2`, then double-click `Tropfen.pyw` |

`SHA256SUMS.txt` contains the checksums. `UNTERSCHRIFT.txt` is the signature for automatic updates; it is made on the author's own
PC. Once your Tropfen has seen the first signed version, not even someone who takes over the GitHub account can slip you a fake update
([how it works](docs/SPEC.md#7c-signed-updates-397)).

---

## Ready in five minutes

1. **Create a keyring:** page “Keys” → “New keyring…” → enter a name, for example “Anna”. Tropfen generates all four keys.
2. **Share it:** “One-time QR…” (the phone scans it, you say the code on the phone), “Device sync…” for your own devices, or
   “Save to file…”, for example on a USB stick. Meeting in person is safest.
3. **Compare:** the fingerprint on the “Keys” page is the same on both sides.
4. **Write:** page “Message” → choose “Anna” → type a text → “Encrypt” → “Copy” → send it.
5. **Read:** copy the code you received → “Paste and decrypt”.

As long as “Default (publicly known)” is selected, nothing is secret: these keys are part of the program. They are only for trying
things out. The complete help is inside the program – button “Help” or F1.

---

## What it looks like

![How Tropfen works](docs/bilder/so-funktionierts-en.png)

### PC

Seven pages instead of one long window. Light and dark, sharp on high-resolution screens, with adjustable font size.

| Drives | What, where and how much |
|---|---|
| ![The window “Drives”](docs/bilder/app-laufwerke-en.png) | ![Choosing the drive](docs/bilder/app-laufwerk-waehlen-en.png) |

| Files | Keys |
|---|---|
| ![The page “Files”](docs/bilder/app-dateien-en.png) | ![The page “Keys”](docs/bilder/app-schluessel-en.png) |

| Settings with the security overview | Help |
|---|---|
| ![The page “Settings”](docs/bilder/app-einstellungen-en.png) | ![The help window](docs/bilder/app-hilfe-en.png) |

### Android

The same app, arranged for the phone. “Share → Tropfen” works from any other app.

![Tropfen on Android](docs/bilder/android-en.png)

### Discord

Discord itself only sees the code. The plain text appears right below the message, only for you.

| In the chat | The Tropfen window |
|---|---|
| ![Decrypted messages in the chat](docs/bilder/discord-chat-en.png) | ![The Tropfen window in Discord](docs/bilder/discord-panel-en.png) |

### Web app and browser extension

| On the PC | On the phone |
|---|---|
| ![Tropfen web app](docs/bilder/web-pc-en.png) | ![Tropfen web app on the phone](docs/bilder/web-handy-en.png) |

The web app runs completely in the browser; nothing goes to a server. The [demo](https://chaosmax4-hash.github.io/tropfen/demo.html)
shows two people writing to each other – and what someone in between sees:

![Demo with Anna and Bert](docs/bilder/web-demo-en.png)

The extension only runs on websites you allow: open the website, click the Tropfen icon, “Allow on this website”. Then there is a
lock on the text fields there, and a button that decrypts codes on the page. The website never gets the decrypted text.

---

## Security in short

| Layer | What it is | What for |
|---|---|---|
| S1 | Tropfen's own alphabet: dictionary, permutation, digraphs, Feistel network | disguise – alone it does not protect |
| S2 | XChaCha20-Poly1305, keys from Argon2id and scrypt | real encryption, fast |
| S3 | SHAKE256, XChaCha20-Poly1305 and AES-256 in a row, HMAC-SHA-512 | highest security, the default – for files and drives always |

* Encryption always happens in this order: S1 → S2 → S3. That applies to messages, files, drives, the direct link, device sync
  and the one-time QR.
* Your keys stay on your device. “Protect…” encrypts them there, with your user account, a password, your fingerprint or a security key.
* Quantum computers: messages, files, drives and sync only use symmetric methods with 256-bit keys. The key exchange when
  connecting live combines X25519 with ML-KEM-1024.
* Extra layers: if you like, four more methods – Kalyna, Kuznyechik, SM4 and ARIA – lie on top of S3, or all nine: also Camellia, SEED, LEA,
  Serpent and Twofish. Each has its own key. If one of them had a backdoor, the others would still protect.
* The signature (Ed25519) sits inside the encryption and cannot be seen from outside. It would not withstand a large quantum computer.
  But such a computer could forge it only with your keyring, and it still could not read anything.
* All formats are described openly, with test values: [docs/SPEC.md](docs/SPEC.md).
* Honestly: Tropfen is checked against official test values and between all versions, but **not by independent experts**. No
  encryption helps against malware on your own device.

## Frequent questions

* **It cannot be decrypted.** Do both sides have the same keyring? Compare the fingerprint. Was the code copied completely?
* **Live does not connect.** Is live on at the other side? “Set up and test…” checks the path. In Discord or a game, turn off noise
  suppression, echo cancellation and automatic gain.
* **Nothing is found in the image.** It was shrunk or saved again on the way. Ask for the original.
* **Android says “App not installed”.** The new APK has a different signature. Save your keyrings to files, uninstall the old app,
  install the new one.
* **Do I need internet?** No. Only device sync and updates use it.
* **I lost my keyring.** Then nothing can be decrypted any more; there is no back door. Keep a copy on a USB stick or use device sync.
* **How do updates work?** Tropfen looks for new versions at start and every 6 hours, downloads them in the background, checks
  checksum and signature and installs them when you quit. You can turn that off under “Settings”.

More answers: help in the program, chapters 19 and 20.

## Documentation

| | |
|---|---|
| Help in the program | everything step by step, in four languages |
| [docs/SPEC.md](docs/SPEC.md) | all formats byte by byte, with test values |
| [docs/TECHNIK.md](docs/TECHNIK.md) | radio modem, key derivation, program structure (German) |
| [docs/VERLAUF.md](docs/VERLAUF.md) | what was new in older versions (German) |
| [docs/](docs/README.md) | extensions, your own languages, live radio on macOS and Linux, reproducible builds (German) |
| [discord/LIESMICH.txt](discord/LIESMICH.txt), [android/LIESMICH_ANDROID.txt](android/LIESMICH_ANDROID.txt) | plugin and phone app in detail (German) |

## For developers

```bash
python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow
python Tropfen.pyw                     # start the app
python tests/run_all.py --schnell      # the quick Python tests
cd discord && npm install && npm test  # plugin, web app, extension: build and run all tests
```

`tropfen/` core and app · `android/` phone app (Chaquopy + tkweb) · `discord/` plugin, web app and extension (sources) ·
`web/`, `browser-extension/` finished versions · `tests/`, `discord/test/` tests · `packaging/` packages · `docs/` documentation.

GitHub never builds a package. It runs the tests and tries out the finished files on Windows, Linux, macOS and Android. The packages are made
elsewhere with [`packaging/`](packaging/selbst-bauen) and signed on the author's PC, the only place that has the key.

## Legal notes

* **License:** [MIT](LICENSE) – free to use, change and pass on, also commercially. No warranty.
* **Discord** does not officially allow modified clients such as BetterDiscord and Vencord. Use them at your own risk.
* **Radio:** encryption is forbidden in amateur radio. For PMR446, Freenet and CB it depends on the country whether data transmission
  is allowed.
* **Laws on encryption** differ from country to country. Whoever passes Tropfen on or uses it elsewhere is responsible for following them.
* **Default keys** (A1B2C3D4 / DULLUNGEN / DACHADUS / ÖLLERS55) are public – for trying things out only.
