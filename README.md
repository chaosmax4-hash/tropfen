# Tropfen

[![Latest version](https://img.shields.io/github/v/release/chaosmax4-hash/tropfen?label=version)](../../releases/latest)
[![Tests](https://github.com/chaosmax4-hash/tropfen/actions/workflows/tests.yml/badge.svg)](../../actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Encryption for text, files, pictures and sound – on PC, phone, in Discord and in the browser.**
Tropfen turns a message into secret text that only someone with the same keyring can read. Send it any way you like: as a
chat message, as a file, invisibly inside a photo, as a sound file, or live over a radio, a cable or a voice chat – also as
a voice message.

**[Download](../../releases/latest)** · **[Open in the browser](https://chaosmax4-hash.github.io/tropfen/)** ·
**[Watch the demo](https://chaosmax4-hash.github.io/tropfen/demo.html)** · **[Questions](#frequent-questions)** ·
*[Deutsch](README.de.md)*

![Tropfen – main window](docs/bilder/app-main-window-en.png)

---

## What can Tropfen do?

| | |
|---|---|
| **Three stages** | S1 obfuscation · S2 XChaCha20-Poly1305 · S3 high security (SHAKE256 → XChaCha20 → AES-256, Argon2id 320 MiB + scrypt) |
| **Files and folders** | any size (many GB, videos, photos, archives); name, size and date are encrypted too |
| **Drives and folders (like BitLocker)** | whole disks, USB sticks, single folders (they stay where they are) or containers – S1 → S2 → S3 (the real S1 with 1a–1d per sector, then two XTS-AES-256 layers), opened only with the whole keyring; existing data stays, runs in the background; recovery key with 512 characters or none; also above or below BitLocker (Windows; containers and folders on Linux too) |
| **Hide in a picture** | encrypt a file and put it invisibly into a photo – in the chat you only see a picture |
| **Keyrings** | one keyring per person, fingerprint to compare, ▦ one-time QR, ⟳ device sync (encrypted) |
| **Live radio** | sound connection over a radio, a cable or Discord voice: chat, files, key exchange (X25519 + ML-KEM-1024, quantum-safe) |
| **Talk key** | hold, speak, release – the voice message arrives encrypted and is played at once |
| **Sound files** | OFDM radio modem up to 29.7 kbit/s with channel test and error protection 1/3 … 5/6, or simple BFSK |
| **Discord** | plugin for BetterDiscord/Vencord: encrypts and decrypts messages automatically, live link, help |
| **Web and browser** | web app (offline, installable) and extension for Chrome, Edge, Firefox – with everything: text, files, pictures, live link, talk key, help |
| **Languages** | English, German, Simplified Chinese (简体中文) and Japanese (日本語), more with language files; extensions without program code |

All versions understand each other – what the PC encrypts can be opened by the phone, the plugin and the web app.

### What is available where?

| | PC | Android | Discord (plugin or in the browser*) | Web app | Browser extension |
|---|:-:|:-:|:-:|:-:|:-:|
| Text S1 / S2 / S3 | yes | yes | yes, automatic in the chat | yes | yes, in text fields on websites you allow |
| Files and folders (.trpf) | yes | yes | yes | yes | yes |
| Hide a file in a photo | yes | yes | yes | yes | yes |
| Keyrings, fingerprint, ▦ one-time QR | yes | yes | yes | yes | yes |
| ⟳ Device sync (encrypted) | yes | yes | yes | yes | yes |
| Live radio / direct link, quantum-safe key exchange | yes | yes | yes | yes | yes (own tab) |
| Talk key (voice messages) | yes | yes | yes | yes | yes |
| Sound files (WAV, BFSK/OFDM), channel test | yes | yes | – | – | – |
| Encrypt drives and folders (like BitLocker, also above/below BitLocker) | yes: Windows, Linux** | – | – | – | – |
| Help with chapters and search | yes | yes | yes | yes | yes |
| German / English, extensions | yes | yes | yes | yes | yes |
| ⟳ Automatic updates from GitHub (with checksum and signature) | yes (macOS: note) | yes | yes: BetterDiscord, in the browser (Vencord: note) | yes | yes: fixed folder, kept current by the app |

\* **Discord in the browser** (discord.com): the browser extension starts Tropfen there by itself – everything as in the
Discord plugin, without BetterDiscord or Vencord. It shares its keyrings with the extension's popup window.

\*\* **Drives** need direct access to disks and administrator rights – Android, browsers and Discord do not allow that at all.
On Windows, Tropfen mounts them with the built-in iSCSI initiator (no third-party driver). On Linux, containers and single
folders work by click: Linux asks for your password once, then a container is a normal drive and a folder stays in its place
(FUSE and a loop device, no extra package). Whole drives and USB sticks are encrypted on Windows, but also open on Linux.
macOS: no drives. The Windows drive
C: itself is not possible – use BitLocker for it and a Tropfen container on top.

---

## Download

Everything is under **[Releases](../../releases/latest)** – with `SHA256SUMS.txt` to check it. Automatic updates are signed on the author's own PC, not on GitHub ([how it works](docs/SPEC.md#7c-signed-updates-397)).

| Platform | File | Note |
|---|---|---|
| **Windows** 10/11 | `Tropfen-…-windows-x64.msi` (installer) or `…-windows-x64-portable.zip` | 32-bit Windows: `…-windows-x86…`. SmartScreen: “More info” → “Run anyway” |
| **macOS** | `Tropfen-…-macos-arm64.dmg` (Apple Silicon) or `…-macos-x64.dmg` (Intel) | open it, drag Tropfen to “Applications”; first start: right-click → “Open” |
| **Linux** | `Tropfen-…-linux-x64.AppImage` or `.tar.gz` | make it executable and start it |
| **Android** 7–17 | `Tropfen-…-android.apk` (built on the author's PC with the Tropfen key; very old 32-bit phones: `…-android-32bit.apk`) | copy it to the phone and tap it; updates for example with [Obtainium](https://apps.obtainium.imranr.dev/redirect?r=obtainium://add/https://github.com/chaosmax4-hash/tropfen) |
| **Discord** (BetterDiscord) | `Tropfen.plugin.js` | or `BD_INSTALLIEREN.bat` from [`discord/`](discord/) |
| **Discord** (Vencord) | `TropfenDiscord_1_4.zip` | `VENCORD_INSTALLIEREN.bat` builds Vencord with the plugin |
| **Web app** | – | [chaosmax4-hash.github.io/tropfen](https://chaosmax4-hash.github.io/tropfen/) · [demo with Anna & Bert](https://chaosmax4-hash.github.io/tropfen/demo.html) |
| **Browser extension** (also for Discord in the browser) | `Tropfen-Browser-Erweiterung-…-chrome-edge.zip` / `…-firefox.zip` | developer mode → “Load unpacked” → best choose the folder `Browser-Erweiterung` that the Tropfen app keeps current (next to `Tropfen.pyw` or `%LOCALAPPDATA%\Tropfen\Browser-Erweiterung`) |
| **Python** (all systems) | `Tropfen_…zip` (source with `Tropfen.pyw`) | `pip install "git+https://github.com/chaosmax4-hash/tropfen"` · Scoop: `scoop bucket add tropfen https://github.com/chaosmax4-hash/tropfen; scoop install tropfen` |

---

## What it looks like

The interface follows the language of your system (English, German, Chinese or Japanese; English for all others). Most of the pictures below show the German version.

![How Tropfen works](docs/bilder/so-funktionierts.png)

### PC (Windows, macOS, Linux)

The input is at the top, below it the **live bar** (sound connection in 1–3 clicks), the keyrings and the saved people.
After “Encode” the secret text is in the output:

![Tropfen – encrypted text in the output](docs/bilder/app-verschluesselt.png)

<details>
<summary><b>See the whole window</b></summary>

![Tropfen – the whole main window](docs/bilder/app-komplett.png)
</details>

**Live radio** (“More…”): devices, its own message field, direct link with chat, files and talk key.

![Tropfen – live radio window](docs/bilder/app-live-funk.png)

**Help and documentation** – in five parts (getting started · how to · when something does not work · security and technology ·
what is new), with chapter selection and search:

![Tropfen – help with chapters and search](docs/bilder/app-help-en.png)

### Android

The same interface on the phone – live radio over microphone and speaker, “Share → Tropfen” from any app.

![Tropfen on Android](docs/bilder/android.png)

| Live radio on the phone (message, talk key) | Help with chapters |
|---|---|
| ![Android – live radio and help](docs/bilder/android-live-hilfe.png) | The help has parts and chapters on the phone as well: tap a chapter and Tropfen jumps there. |

### Discord plugin

Tropfen messages are decrypted right below the message – Discord itself only sees secret text.

![Discord – decrypted messages](docs/bilder/discord-chat.png)

| Panel (lock per channel, files, pictures, sync …) | Live link (sound over a virtual cable, talk key) |
|---|---|
| ![Discord – Tropfen panel](docs/bilder/discord-panel.png) | ![Discord – live link](docs/bilder/discord-live-link.png) |

### Web app and browser extension

| On the PC | On the phone |
|---|---|
| ![Tropfen web app](docs/bilder/web-app.png) | ![Tropfen web app on the phone](docs/bilder/web-app-handy.png) |

The web app runs completely in the browser (can be installed as an app and works offline) – nothing goes to a server.
Under **Files** you can encrypt files or **hide them in a photo**:

![Tropfen web app – files and pictures](docs/bilder/web-app-dateien.png)

**Try it without installing:** the demo shows two people (Anna and Bert) who write to each other encrypted – plain text on the
left, in the middle what someone in between sees, plain text again on the right:

![Tropfen web app – demo with Anna and Bert](docs/bilder/web-demo.png)

**Browser extension** (Chrome, Edge, Firefox): only runs on websites that you allow – one click on the icon, “Allow on this
website”. There you get a lock on text fields and the button “Tropfen: decrypt” when you point at a secret text. The page itself
never gets the plain text. The popup window has everything the web app has.

**Discord in the browser:** on discord.com Tropfen starts automatically with the extension – a lock next to the chat field,
received messages and `.trpf` attachments are decrypted by themselves, a right-click on the lock opens the panel, exactly as in
the Discord plugin. The calculations run inside the extension (Discord's security rules do not slow them down); keyrings made
in the popup window are in Discord at once.

**Live and help in the browser too:** web app and extension have the same sound connection as app and plugin (chat, files, talk
key, key exchange X25519 + ML-KEM-1024) – over speaker and microphone or a virtual cable – and the same help with all chapters.
In the Discord plugin the help is in the panel.

| Live in the web app (message received from the Tropfen app) | Help in the web app (search, chapters) |
|---|---|
| ![Web app – live link](docs/bilder/web-live.png) | ![Web app – help](docs/bilder/web-hilfe.png) |

![Browser extension decrypts in a forum](docs/bilder/browser-erweiterung.png)

### Hide a file in a photo (all platforms)

A photo in, an encrypted file in – out comes a photo that looks completely normal. Only someone with the keyring gets the file
back. Works on the PC, on the phone, in the Discord plugin and in the web app.

![Hide a file in a photo](docs/bilder/bild-versteck.png)

---

## Start in 5 minutes

1. **Your own keys:** “Generate everything new…” – Tropfen rolls all secrets and saves the keyring. As long as the red default
   values are there, nothing is secret.
2. **Add a person:** “Save current as…” (for example “Anna”).
3. **Pass it on:** in person, on a USB stick, as ▦ one-time QR, or automatically at the first “Live connect”.
   Then compare the **fingerprint**.
4. **Write:** enter text → “Encode” → copy the secret text and send it.
5. **Read:** paste the secret text (or “Decrypt from clipboard”) → “Decode”.

More: button **“Help / documentation”** in the program (or F1), with search. The same help is in the Discord plugin
(“Help & documentation”) and in the web app and extension (tab “Help”).

## Live radio and voice messages

* **Live bar:** choose where to listen and where to send → both sides press **“Live connect”** → the first time, read the
  6-digit comparison code to each other → write, send files, talk.
* **Talk key:** hold it and speak, release = send (on the phone: tap, speak, tap again). The other side plays the message at
  once (about 4 KB per second, up to 60 seconds).
* **Over Discord or games:** “As game microphone…” sets up a virtual cable (VB-CABLE); the **setup help** checks the way with
  test tones. The Discord plugin has the same live link.
* **In the browser:** web app and extension have the tab **Live** – over speaker and microphone (for example with a phone next
  to it) or a virtual cable. All versions connect to each other.
* **Speed and error protection** adapt themselves in each direction; “Quality test” measures again. Error protection **1/3** is
  the most robust one (for very weak connections).

## Security in short

| Stage | Method | What for |
|---|---|---|
| S1 | obfuscation (lexicon, permutation, digraph, Feistel) | only against curious eyes |
| S2 | XChaCha20-Poly1305, keys from Argon2id + scrypt | real encryption, fast |
| S3 | SHAKE256 → XChaCha20-Poly1305 → AES-256, HMAC-SHA-512, random salt | high security (recommended) |

* **S1 always runs first**, then S2 and (at stage 3) S3 – for messages, files, drives, the direct link, device sync and the
  one-time QR.
* Key exchange of the direct link: hybrid X25519 + ML-KEM-1024 (NIST level 5; ML-KEM-768 with older partners), with a comparison
  code – secure as long as one of the two holds.
* **Quantum computers:** text, files, pictures and sync are purely symmetric (256-bit keys: XChaCha20, AES-256, SHAKE256) and not
  affected; the key exchange is post-quantum secure. Safest: pass on the keyring in person, use stage 3 and your own rolled keys.
  Help, chapter 20.
* Device sync: only encrypted (Argon2id, then S1 and XChaCha20-Poly1305) – there are no readable keys at the storage place.
* All formats are described openly: [docs/SPEC.md](docs/SPEC.md) with test vectors; builds are reproducible:
  [docs/REPRODUZIERBAR.md](docs/REPRODUZIERBAR.md).
* Honestly: tested against test vectors and between all versions, **not independently audited**.

## Frequent questions

* **Decryption does not work?** Both sides need the same keyring – compare the fingerprint; was the whole text copied?
* **Live does not connect?** Is live switched on at the other side? The right devices? Use the setup help; in Discord or a game
  switch off noise suppression, echo cancellation and automatic volume.
* **Nothing found in the picture?** The picture was compressed again on the way – send the original file.
* **Android “App not installed”?** Different signature: export the keyrings, uninstall the old app, install the new one. The APKs
  in the releases are built on the author's PC with the Tropfen key – updates install over them.
* **Is Tropfen safe against quantum computers?** Text, files and sync: yes (256-bit keys, purely symmetric); the key exchange of
  the direct link is hybrid with ML-KEM-1024. Best keep both sides up to date.
* **Do I need the internet?** No. Everything runs on your device – also the web app once it has been loaded. Only device sync needs
  the internet (and it only sends encrypted data).
* **Where are my keys?** Only on your device (PC/Android: settings folder, browser: storage of the page, Discord: plugin data).
  “Protect…” encrypts them there – with the user account (nothing to type) or a password, plus a recovery key. Without
  “Protect…” they are **readable** on the device, and the app says so.
* **How does Tropfen stay current?** By itself: at the start and every 6 hours Tropfen looks for the newest release, downloads it in
  the background, checks the checksum and installs it silently (Windows, Linux, Android, Python version, BetterDiscord plugin, web
  app). The browser extension (also for Discord in the browser) is in a fixed folder that the Tropfen app keeps current –
  Chrome/Edge takes it over at the next start. macOS and Vencord show a note with a download link.
* **I lost the keyring.** Then nothing can be decrypted any more – there is no back door. So keep the keyring as a file (for example
  on a USB stick) or use device sync.
* More: help in the program, chapter 18 “Frequent questions and fixes”.

## Documentation

| | |
|---|---|
| [README.de.md](README.de.md) | this page in German |
| [docs/SPEC.md](docs/SPEC.md) | all formats, with test vectors in `tests/vectors/` (English) |
| [LIESMICH.txt](LIESMICH.txt) | guide for the PC app, all changes (German) |
| [android/LIESMICH_ANDROID.txt](android/LIESMICH_ANDROID.txt) | Android app: installing, building (German) |
| [discord/LIESMICH.txt](discord/LIESMICH.txt) | Discord plugin (BetterDiscord/Vencord), live link (German) |
| [docs/](docs/README.md) | extensions, live link on macOS/Linux, reproducible builds, pictures (German) |

The help inside the program is complete in English and German.

## For developers

```bash
python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow
python Tropfen.pyw                     # start the PC app (Python 3.9 or newer)
python tests/run_all.py --schnell      # all quick Python tests
cd discord && npm install && npm test  # build plugin, web app, extension and run all JS tests
```

`tropfen/` core and PC app · `android/` Android (Chaquopy + tkweb) · `discord/` plugin, web app, extension (sources) ·
`web/`, `browser-extension/` built versions · `tests/`, `discord/test/` tests · `packaging/` installers · `docs/` documentation.
GitHub builds every version for PC, web and Discord automatically (Actions). The Android APK is built only on the author's PC
(package “APK selbst bauen”) and added to the release unchanged.

## Legal notes

* **License:** [MIT](LICENSE) – free to use, change and pass on, also commercially.
* **No warranty:** Tropfen comes without any guarantee. The encryption was tested against test vectors and between all versions, but
  **not audited independently**. For secrets that lives depend on, please also use established tools (for example Signal).
* **Discord:** client mods like BetterDiscord and Vencord violate Discord's terms of service. Use at your own risk.
* **Radio:** encrypted transmissions are prohibited on amateur radio; on PMR446, Freenet and CB, data transmissions are restricted
  depending on country and channel. Check the rules of your country before sending.
* **Export:** Tropfen is freely published open-source cryptography. Whoever passes it on to other countries or uses it there is
  responsible for complying with the laws there.
* **Default keys** (A1B2C3D4 / DULLUNGEN / DACHADUS / ÖLLERS55) are public – camouflage only, no secrecy.
