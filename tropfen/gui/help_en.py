"""English help (Punkt 38): a complete but shorter guide; the German help (help.py) has every technical detail."""
from tropfen.version import VERSION

HELP_TEXT_EN = r"""
TROPFEN {{VERSION}} – Help (English)

Contents: 1. Overview · 2. Quick start · 3. The three stages · 4. Keyrings · 5. Files, folders and images · 6. One-time QR ·
7. Device sync · 8. Sound: WAV, live radio and direct link · 9. Setup help and loop test · 10. Discord plugin, web app and
browser extension · 11. Extensions and languages · 12. Command line · 13. Security and legal notes

1. Overview
   Tropfen encrypts text and files. The same formats work everywhere: the PC app (Windows, macOS, Linux), the Android app,
   the Discord plugin (BetterDiscord/Vencord), the web app and the browser extension. Text becomes a code of letters and
   digits that you can send through any chat; files become “name.ext.trpf”. Sound (WAV files or live through a sound card,
   radio or virtual cable) can carry the same data.
   The complete German help (menu language “Deutsch”) contains every technical detail and all tables.

2. Quick start
   1. Create your own keyring: click “Roll” next to master S1, S2 and S3 (and the additional key), then
      “Save current as…” and give it a name (for example the person you write to).
   2. Give the keyring to the other person – in person, as a file on a USB stick, as a one-time QR code (section 6) or
      through the key exchange of the direct link. Never send keys through the chat you want to protect.
   3. Type your text, choose “Up to stage” (3 is the default) and click “Encode”. Copy the result and send it.
   4. The other side pastes the code and clicks “Decode” (or “Decrypt from clipboard”).
   Keyboard: Ctrl+Enter encode, Ctrl+Shift+Enter decode, Ctrl+Plus/Minus/0 font size, F1 help.

3. The three stages
   S1 – obfuscation only (no cryptographic protection), handy against casual reading.
   S2 – XChaCha20-Poly1305 with a fresh key per message, derived from master S2 (Argon2id + scrypt + HKDF).
   S3 – high security: SHAKE256, XChaCha20-Poly1305 and AES-256 in series, Argon2id with 320 MiB plus scrypt and an
        HMAC-SHA-512 check; needs master S3 and the additional key. Takes a few seconds per message.
   Decoding detects the stage by itself. The default keys are public – they only disguise, they do not protect.

4. Keyrings
   A keyring holds master S1/S2/S3 and the additional key (optionally calendar and audio settings) in ONE file (.json or
   .wav). “Saved keyrings (people)” keeps them after closing; “Use” loads one. Compare the fingerprint (XXXX-XXXX-…)
   with the other person to be sure you have the same keyring. Keyring files are NOT encrypted – keep them private.

5. Files, folders and images
   “Encrypt file…” works for any size (constant memory, tested far beyond gigabytes); name, size and date are encrypted
   too. “Encrypt folder…” packs a whole folder into one .trpf (or encrypts every file separately); decrypting restores the
   folder. “🖼 Hide in image…” encrypts a file and hides it invisibly inside a picture (any photo: JPG, PNG, WebP …; the result
   is a PNG; pictures that are too small are enlarged automatically) – the chat only shows a photo;
   “Decrypt file…” accepts such images. Decrypted images get a preview. Drag files onto the window or the Tropfen icon;
   on Windows also right-click → “Encrypt with Tropfen”, “Send to → Tropfen” and double-click on .trpf (“Explorer
   integration…”). After encrypting you can drag the result out of the window or open its folder.

6. One-time QR
   “▦ One-time QR…” shows the current keyring as a still QR code. It is valid for 5, 15 or 60 minutes and each device
   accepts it only once; optionally it is protected with an 8-character code that you say aloud. Scanning it with a phone
   camera opens Tropfen Web (the keyring never goes to a server); in the app or plugin paste the link instead.

7. Device sync
   “⟳ Device sync…” keeps your saved keyrings the same on PC, phone, Discord plugin and web app. Everything is stored in
   one encrypted vault (Argon2id + XChaCha20-Poly1305) in a place you choose: a cloud folder (OneDrive, Dropbox, Google
   Drive …), a private GitHub gist or repository, your own small server (tools/sync_server.py) or a file you copy
   yourself. Use the same sync password on every device. Changes and deletions are carried over.

8. Sound: WAV, live radio and direct link
   Output format “Audio WAV” turns a message into sound (fast OFDM modem or simple two-tone BFSK). Long messages are split
   into sessions; missing parts can be sent again (“Top-up WAV…”). The channel test measures a radio or cable link and
   recommends the fastest safe setting.
   Live radio sends directly through the sound card. “Live connect” builds a direct link between two programs: chat and
   files in both directions, encrypted with the keyring or a key exchange (X25519 + ML-KEM-768, confirmed with a
   comparison code). The speed adapts per direction; a quality test re-measures it. Transfers continue where they
   stopped: after a disconnect Tropfen sends unfinished files again automatically, and the receiver keeps what already
   arrived (also after a restart). Without a connection, live radio goes to everyone listening; the sender collects the
   confirmations of all receivers.
   “As game microphone…” lets games and Discord use Tropfen as a microphone (virtual cable, e.g. VB-CABLE on Windows).
   🎙 Talk key (new in 3.9.1, live bar, Live radio window, Discord plugin): hold it and talk; on release the voice
   message goes out encrypted (connected: over the direct link, otherwise live radio to everyone). Short tap = start,
   tap again = send (handy on phones). The other side plays it at once and keeps it in the receive folder
   (“Sprachnachricht-…wav”, 8 kHz, about 4 KB per second, at most 60 seconds).
   Error protection 1/3 (new in 3.9.1): even more robust than 1/2 (about 2 dB less signal needed, ⅔ of the speed);
   “Auto” uses it by itself when the signal is very weak. Versions up to 3.9 cannot receive 1/3 – update both sides.
   The Live radio window (“More…”) has its own “Message:” field (same text as the main input field, Enter = send).

9. Setup help and loop test
   “🧭 Setup help…” in the live bar chooses the output (“Send to”, e.g. CABLE Input) and a check input (e.g. CABLE Output)
   and plays two seconds of test tones while listening. The result shows level, signal-to-noise ratio and delay plus
   tips (wrong device, too quiet, overdriven, filters on). The Discord plugin has the same test.

10. Discord plugin, web app and browser extension
   The plugin encrypts your messages before Discord sends them (🔒 in the chat bar) and decrypts received ones
   automatically; files can be encrypted, hidden in images and sent; decrypted messages can be searched later (the
   search index is stored only encrypted). The web app (installable, works offline) and the browser extension (lock
   button on text fields, decrypt marked text) offer text, files, keyrings, sync, QR and extensions.

11. Extensions and languages
   Extensions are single JSON files (no program code): text snippets (“:greeting” is replaced before encrypting),
   search-and-replace rules before encrypting / after decrypting, and extra languages. App: put them into the folder
   shown by “🧩 Extensions…” and restart; plugin and web app: “🧩 Load extension …”. Format: docs/ERWEITERUNGEN.md.
   Language: “Language: automatic” follows the system (plugin: Discord, web: the browser). German and English are built
   in; anyone can add a language file (template: python tools/i18n_extract.py vorlage).

12. Command line
   tropfen --hilfe shows all commands, e.g. encoding and decoding text, encrypting files and folders
   (ordner-verschluesseln) and device sync (sync).

13. Security and legal notes
   The cryptography is checked against test vectors and between all implementations (Python, JavaScript/WebAssembly),
   but it has not been independently audited. Tropfen comes without warranty (MIT license).
   Encrypted transmissions are forbidden in amateur radio; PMR446, Freenet and CB data transmissions are restricted
   depending on the country. Observe the encryption laws of the countries where you use Tropfen.
   Client mods like BetterDiscord and Vencord violate the Discord Terms of Service.
""".replace("{{VERSION}}", VERSION)
