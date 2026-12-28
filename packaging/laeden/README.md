# Texts for the extension stores

Everything a store asks for, ready to copy. Uploading needs the author's own account in each store, so nobody else can do it:
[addons.mozilla.org](https://addons.mozilla.org/developers/) (free), [Microsoft Edge](https://partner.microsoft.com/dashboard/microsoftedge) (free),
[Chrome Web Store](https://chrome.google.com/webstore/devconsole) (5 US dollars once).

| Store | File from the release | Notes |
|---|---|---|
| Firefox | `Tropfen-Browser-Erweiterung-…-firefox.zip` | Mozilla asks for the source because the code is bundled: attach `Tropfen_….zip` and the build steps below |
| Edge, Chrome | `Tropfen-Browser-Erweiterung-…-chrome-edge.zip` | the same file for both |

Pictures: `docs/bilder/web-pc-en.png`, `discord-chat-en.png`, `discord-panel-en.png`, `web-demo-en.png` (German: without `-en`). Icon: `browser-extension/icon128.png`.
Category: Privacy & Security. License: MIT. Support: `https://github.com/chaosmax4-hash/tropfen/discussions`.

## Name
Tropfen – encrypted messages and files

## Short text (at most 132 characters)
* EN: Encrypt messages and files right in the chat. Three layers, your own keys, no account, no server.
* DE: Nachrichten und Dateien gleich im Chat verschlüsseln. Drei Schichten, eigene Schlüssel, kein Konto, kein Server.

## Description, English
Tropfen turns a text into a code that only someone with the same keyring can read. You send it any way you like.

* Reads and writes encrypted right in the chat of Discord, WhatsApp Web, Telegram Web, Slack, Teams and others – only on sites you allow.
* Files and folders of any size, also split into parts, hidden in a photo or with extra data that repairs damage.
* Drive files: a safe in a single file, with folders inside.
* Keyrings with a fingerprint to compare; pass them on by one-time QR, device sync or file.
* Protected with a password, fingerprint or security key. Alt + Shift + L locks at once.
* Understands the Tropfen apps for Windows, Linux, macOS and Android and the Discord plugin.

Everything is calculated on your device: S1 (Tropfen's own alphabet), then XChaCha20-Poly1305, then SHAKE256, XChaCha20-Poly1305 and AES-256 with a second, independent
key. The formats are public, with test vectors. No independent experts have checked it yet.

## Beschreibung, Deutsch
Tropfen macht aus einem Text einen Code, den nur lesen kann, wer denselben Schlüsselbund hat. Du verschickst ihn, wie du willst.

* Liest und schreibt verschlüsselt gleich im Chat von Discord, WhatsApp Web, Telegram Web, Slack, Teams und anderen – nur auf Websites, die du erlaubst.
* Dateien und Ordner jeder Größe, auch in Teilen, versteckt in einem Foto oder mit Zusatzdaten, die Schäden reparieren.
* Laufwerk-Dateien: ein Tresor in einer einzigen Datei, mit Ordnern darin.
* Schlüsselbunde mit Fingerabdruck zum Vergleichen; weitergeben per Einmal-QR, Geräte-Sync oder Datei.
* Geschützt mit Passwort, Fingerabdruck oder Sicherheitsschlüssel. Alt + Umschalt + L sperrt sofort.
* Versteht sich mit den Tropfen-Apps für Windows, Linux, macOS und Android und mit dem Discord-Plugin.

Gerechnet wird nur auf deinem Gerät: S1 (Tropfens eigenes Alphabet), dann XChaCha20-Poly1305, dann SHAKE256, XChaCha20-Poly1305 und AES-256 mit einem zweiten,
unabhängigen Schlüssel. Die Formate sind offen, mit Testwerten. Unabhängige Fachleute haben es noch nicht geprüft.

## Why each permission
| Permission | Reason |
|---|---|
| `storage`, `unlimitedStorage` | your keyrings and settings, only on this device |
| `contextMenus` | “Tropfen” in the right-click menu over selected text |
| `activeTab`, `scripting` | putting the code into the text field you clicked, and starting on sites you allow |
| `idle` | locking by itself after a while without input or with the screen |
| `cdn.discordapp.com`, `media.discordapp.net` | loading encrypted attachments in Discord |
| all other sites (optional) | asked for one by one, only when you click “Allow on this website” |

## Privacy
The author receives nothing: no account, no server, no statistics, no advertising. Tropfen connects to the internet only when you ask for it: device sync to the place
you choose (your GitHub or your own server; encrypted before it leaves the device) and loading encrypted attachments in Discord. No code is loaded from outside.

## For reviewers: building it yourself
Node 22, no other tools: `cd discord && npm ci && npm run build` gives `browser-extension/`, byte for byte (`docs/REPRODUZIERBAR.md`).
The WebAssembly comes from `discord/wasm/` and is contained in the source as a finished file; `node build.mjs --kern` rebuilds it with clang.
