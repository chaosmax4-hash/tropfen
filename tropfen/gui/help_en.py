"""English help (Punkt 38): the same structure as the German help (parts A–E); the German help (help.py) keeps a few
   more technical tables. Chapter numbers here are the English ones."""
from tropfen.version import VERSION

HELP_TEXT_EN = r"""
TROPFEN {{VERSION}} – HELP & DOCUMENTATION

Contents (choose a “Chapter” at the top or use “Search”):
   PART A – GETTING STARTED
      1. What is Tropfen?
      2. First steps in 5 minutes
      3. The main window from top to bottom
      4. Words explained
   PART B – HOW TO
      5. Encrypting and decrypting text
      6. Files, folders, images and drives
      7. Keyrings, people and one-time QR
      8. Device sync
      9. Live radio in 1–3 clicks: the live bar
      10. Direct link: chat, files and voice messages
      11. Live radio without a connection and the “Live radio” window
      12. Games, Discord and a virtual cable
      13. Sound files: BFSK, OFDM radio modem and channel test
      14. Android app
      15. Discord plugin, web app and browser extension
      16. Extensions and languages
      17. Command line
   PART C – WHEN SOMETHING DOES NOT WORK
      18. Frequent questions and fixes
      19. Messages and what they mean
   PART D – SECURITY AND TECHNOLOGY
      20. Security – what Tropfen protects and what it does not
      21. The three stages in detail
      22. Installation and default values
   PART E – WHAT IS NEW
      23. New in 3.9.7 to 3.9.1
      24. New in 3.9

PART A – GETTING STARTED

1. What is Tropfen?
   Tropfen turns text and files into ciphertext – and back. Only someone with the same keys can read it. The ciphertext
   can travel any way you like: as text (Discord, WhatsApp, e-mail, SMS …), as a file (.trpf), invisibly hidden in a
   photo, as sound (WAV) or live through a radio, an audio cable or a voice chat.
   Tropfen is available as:
    |  PC (Windows, macOS, Linux)   this program – everything described in this help
    |  Android                      the same interface on the phone (APK)
    |  Discord plugin               BetterDiscord/Vencord: encrypts and decrypts chat messages automatically
    |  Web app                      in the browser, also offline: https://chaosmax4-hash.github.io/tropfen/
    |  Browser extension            Chrome, Edge, Firefox: encrypt and decrypt text on any web page – and
    |                               Discord in the browser (discord.com) automatically, like the plugin
   All versions understand each other: what the PC encrypts, the phone, the plugin and the web app can open.
   The most important thing in one sentence: both sides need the same keyring – then “Encode” on one side and “Decode”
   on the other.
   What Tropfen is NOT: it is not a messenger and not a cloud service. Tropfen sends nothing to any server; it only
   transforms – you choose the way the result travels.

2. First steps in 5 minutes
   1) Create your own keys: in the “Keyring” frame click “Generate everything new…”. Tropfen rolls all four secrets
      (master S1, S2, S3 and the additional key) and asks where to save the keyring. As long as the red default values
      are filled in, NOTHING is secret – they are public.
   2) Under “Saved keyrings (people)” click “Save current as…” and give it a name (for example “Anna”). Later you
      choose the keyring for a person and click “Use”.
   3) Give the keyring to the other person – in person, on a USB stick, as a one-time QR code (chapter 7) or through the
      automatic key exchange of “Live connect” (chapter 9). Then compare the fingerprint (read it aloud).
   4) Write: type the text, keep “Up to stage” at 3, click “Encode”. Copy the result (“Copy output”) and send it.
   5) Read: paste the ciphertext (or use “Decrypt from clipboard”) and click “Decode”. The stage is detected.
   Files: “Encrypt file…” (chapter 6). Live with another person: “▶ Live connect” (chapter 9).

3. The main window from top to bottom
   Header: version and “Ready: S1 ✅ S2 ✅ S3 ✅” (❌ = a package is missing, chapter 22), help, light/dark theme,
      language (German, English or your own language file – applies after a restart), “Contrast” and A− / A+.
   Input: what should be encrypted or decrypted. Input format “Auto” recognises 0/1 bits by itself.
   Live radio (live bar): sound connection to the other side – “Listen from” / “Send to”, speed and error protection
      per direction, “▶ Live connect”, “Send (input field)”, “Send file…”, “🎙 Talk (hold)”, “Quality test”,
      “■ Disconnect / off” and “More…” (the Live radio window with every switch). Chapters 9–12.
   Keyring: “Generate everything new…”, “Save keyring…” / “Load keyring…” (.json or .wav) and the fingerprint.
   Saved keyrings (people): your keyrings, “Use”, “Save current as…”, “Delete…”, “⟳ Device sync…”, “▦ One-time QR…”
      and “🧩 Extensions…”.
   S1 / S2 / S3: the four secrets with “Roll” and a strength indicator. Red = default value or weak.
   Up to stage: 1 = obfuscation only, 2 = real encryption, 3 = high security (recommended).
   Calendar: makes a date part of the S1 key (rarely needed).
   Files: “Encrypt file…”, “Encrypt folder…”, “Decrypt file…”, “🖼 Hide in image…”, “File via radio (OFDM WAV)…” and
      “📂 Show result”. You can also drop files on the window.
   Output format: text/code, binary (0/1) or audio WAV.
   Sound (WAV and live radio): method (OFDM radio modem or BFSK), speed and error protection for sound files, the live
      quality test, the channel test without live and – under “Show details” – every single value.
   Buttons: “Encode”, “Decode”, “Decrypt from clipboard”, “Copy output”, “Save…”, “Load… (text/WAV)”; below them the
      output, the status line and the progress bar with “Cancel”.
   Keyboard (PC): Ctrl+Enter = encode, Ctrl+Shift+Enter = decode, Ctrl+Plus / Ctrl+Minus / Ctrl+0 = font size, F1 = help.

4. Words explained
   • Keyring – one file with all four secrets. Whoever has it can read everything – keep it like a house key.
   • Fingerprint – 16 characters calculated from the keyring. Same on both sides = same keys.
   • Stage (S1/S2/S3) – how strong the encryption is. S3 = three different ciphers in series.
   • Ciphertext / code – the encrypted result (letters qwertz… and digits 2–7); anybody may see it.
   • .trpf – an encrypted file; name, size and date are encrypted inside.
   • Live / live radio – Tropfen sends and listens directly through the sound card (radio, cable, speaker/microphone).
   • Direct link – a fixed connection between two Tropfen programs by sound: chat, files, voice messages.
   • Key exchange – on the first connection both sides create new keys together (also quantum-safe); read the 6-digit
     comparison code aloud and confirm it.
   • OFDM / BFSK – two ways to send data as sound: OFDM is fast and robust, BFSK simple and slow.
   • Speed – how fast data is sent (level 1 = very robust … level 13 = very fast). “Auto” measures by itself.
   • Error protection – how many extra check bits travel along: 1/3 most robust, 5/6 fastest.
   • Quality test – a short measurement of the sound path; afterwards Tropfen chooses the right speed.
   • Session / top-up – long data is split into many packets; missing packets are simply sent again.
   • Virtual cable – an audio driver (e.g. VB-CABLE) so games/Discord can hear Tropfen as a microphone.

PART B – HOW TO

5. Encrypting and decrypting text
   Encrypt: type the text → choose “Up to stage” (3 recommended) → output format “Text/code” → “Encode”.
   Decrypt: paste the ciphertext → “Decode”. With “Up to stage” 2 or 3 Tropfen detects stage 2 and 3 by itself.
   Faster: “Decrypt from clipboard” takes what you just copied and decrypts it (also one-time QR links and keyrings).
   Which stage? Stage 3 for anything serious (a few seconds per message, needs about 450 MiB free memory). Stage 2 is
   real encryption as well and faster. Stage 1 is only obfuscation.
   Input format “Auto”: a pure 0/1 sequence (multiple of 8, valid UTF-8) counts as bits, otherwise text. Spaces and line
   breaks at the start/end are kept exactly. Messages of Tropfen 2.0/2.1 are still read.

6. Files, folders, images and drives
   “Encrypt file…” works for any size (videos, photos, PDF, archives …; constant memory, tested far beyond gigabytes);
   name, size and date are encrypted too; the result is “name.ext.trpf”. Stage 3 if “Up to stage” is 3, otherwise 2.
   Like messages, S1 and S2 always come first: stage 2 = S1 + S2, stage 3 = S1 + S2 + S3. For files, S1 is a keystream
   from Master S1 (binary data has no words). Files from Tropfen up to 3.9.6 (without S1) still open.
   “Decrypt file…” checks everything first and only then creates the file with its original name.
   “Encrypt folder…” packs a whole folder into one .trpf (or encrypts every file separately); decrypting restores it.
   Drag files onto the window; on Windows also right-click → “Encrypt with Tropfen”, “Send to → Tropfen”, double-click
   on .trpf and drives in the right-click menu (“Explorer integration…”, see below). “📂 Show result” opens the folder; you can also drag the result out.
   🖼 Hide in image: the file is encrypted (stage 2/3) and hidden invisibly in a picture (lowest bit of red, green, blue).
   • “🖼 Hide in image…” → choose the file → choose a cover picture (photo: JPG, PNG, WebP …; Cancel = plain colour
     picture) → where to save. The result is always a PNG.
   • Pictures that are too small are enlarged automatically; very large photos are reduced to about 3 megapixels.
   • Open it with “Decrypt file…” – Tropfen finds the hidden file by itself.
   • Only use lossless ways: services that recompress pictures destroy the hidden data. Discord keeps the original.
   💽 Encrypt drives (like BitLocker) – button “💽 Encrypt drives…” (Windows, administrator rights): whole hard disks,
   partitions, USB sticks – or a container file that looks like a drive. XTS-AES-256 like BitLocker; the key comes from
   the password via Argon2id + scrypt (like S1/S2).
   • Without losing data (like BitLocker): choose an NTFS drive. Tropfen shrinks the file system by 32 MiB (header and
     keys go there). The drive is back at once – same letter – and is encrypted in the background. You can pause;
     a power cut in the middle does no harm (journal): it continues where it stopped the next time you unlock.
   • Set up new: a partition or a whole disk (e.g. a USB stick) – everything on it is deleted. “Thorough” also encrypts
     the free space so that old remains become unreadable.
   • Container: a file (.tlw) of any size, e.g. on C:, another drive or a USB stick.
   • Recovery key: 48 digits like BitLocker. It is shown once when you create the drive and must be kept safe – without
     the password AND without this key the data is gone forever. Tropfen cannot help then either.
   • Unlock and mount: password or recovery key – the drive appears with its letter in Explorer. “🔒 Disconnect” locks it
     again. Optionally “unlock automatically on this PC” (Windows DPAPI, like BitLocker auto-unlock).
   • “🔑 Manage keys…”: more passwords, change the password, new recovery key.
   • Button “More” (or right-click a drive): “Rename…”, “Back up header…” (also works while locked; helps if the
     header gets damaged – useless without a password; do not keep it on the drive itself), “Restore header backup…”
     “Remove from list” (only the line – the container file stays) and “Open log file” (laufwerke-protokoll.txt in
     the settings folder – helps when looking for errors, contains no passwords).
   • “Remove Tropfen”: decrypts again in the background; afterwards it is a normal NTFS drive.
   • Right in Explorer (like BitLocker): right-click a drive → “Tropfen” → “Encrypt with Tropfen…”, “Lock Tropfen drive
     (disconnect)” or “Manage Tropfen drives…” (Windows 11: first “Show more options”). Double-clicking a .tlw file
     unlocks the container. Windows asks once for admin rights; if the “Drives” window is already open, it takes over
     the request without asking again. If a drive cannot be converted without losing data (C:, BitLocker, not NTFS),
     Tropfen says why and suggests a container on it. Tropfen adds these entries when it starts; “Explorer
     integration…” in the main window turns them off (and on again).
   Together with BitLocker:
   • Tropfen ABOVE BitLocker: put the container on a BitLocker drive (e.g. on C:). On disk, BitLocker is outside and
     Tropfen inside – anyone who wants the data needs both keys.
   • Tropfen BELOW BitLocker: mount the Tropfen drive, then “Turn on BitLocker on it…” (Windows wizard). On disk,
     Tropfen is outside and BitLocker inside.
   • Both at the same time works too.
   How it works: Windows has a built-in iSCSI initiator. Tropfen offers the decrypted view as a virtual disk – only on
   this PC (127.0.0.1) and only with a CHAP password that is new for every mount. Windows mounts it like a real disk.
   No third-party driver, nothing to install. So the “Drives” window must stay open (minimising is fine) while drives
   are mounted; when it is closed or Windows shuts down, Tropfen disconnects them safely.
   Limits (honestly): the Windows drive C: itself is not possible – that needs a boot loader before Windows. Use
   BitLocker for it and a Tropfen container on top. Tropfen is slower than BitLocker (encryption runs in Python, not in
   the Windows kernel). Measured on a test PC: writing to a Tropfen drive about 115–120 MB/s, background encryption
   about 100–150 MB/s – fine for USB sticks and hard disks; on fast NVMe SSDs BitLocker is much faster. One-click
   mounting on Windows only (administrator rights); on Linux (as root) containers work: Tropfen provides the disk and
   shows the open-iscsi (iscsiadm) commands to copy. Android, browsers and Discord cannot mount drives.
   Self-test: tools\laufwerk_selbsttest.bat checks everything with test files only (container, BitLocker on it,
   converting a test VHD, removing Tropfen again). Real drives are not touched.

7. Keyrings, people and one-time QR
   A keyring holds master S1/S2/S3 and the additional key (optionally calendar and audio settings) in ONE file (.json
   or .wav). The fingerprint (XXXX-XXXX-XXXX-XXXX) shows whether two keyrings are the same – compare it by another way
   than the one the keyring came on. Keyring files are NOT encrypted: keep them private, never send them openly.
   “Saved keyrings (people)” keeps them after closing; “Use” loads one, “Save current as…” stores the current one.
   A keyring from a key exchange is stored there automatically.
   ▦ One-time QR: shows the current keyring as a still QR code, valid for 5/15/60 minutes, accepted only ONCE per device,
   optionally protected with an 8-character code you say aloud. A phone camera opens Tropfen Web (nothing goes to a
   server – the content is after the “#” of the address); in the app or plugin paste the link instead.

8. Device sync
   “⟳ Device sync…” keeps your saved keyrings the same on PC, phone, Discord plugin and web app. Everything is stored in
   one encrypted vault (Argon2id + XChaCha20-Poly1305) in a place you choose: a cloud folder (OneDrive, Dropbox, Google
   Drive …), a private GitHub gist or repository, your own small server (tools/sync_server.py) or a file you copy
   yourself. Use the same sync password on every device. Changes and deletions are carried over; “Automatic” syncs at
   start and after every change.

9. Live radio in 1–3 clicks: the live bar
   • “Listen from” (input) and “Send to” (output): sound card, radio interface (Digirig, SignaLink, USB sound card) or
     a virtual cable. “Re-read devices” finds newly plugged devices.
   • Click 1 “▶ Live connect”: starts listening and calls the other side (key exchange always allowed). It is enough if
     both click “Live connect” (or one side while the other already has live on).
   • Click 2 “✓ Code matches” (only the first time with a new partner): read the 6-digit comparison code aloud,
     compare, confirm. The exchanged keyring is remembered; next time no code is needed.
   • Click 3 “Send (input field)” sends the text from the input field; “Send file…” sends files of any size. What the
     other side sends appears in the output, files in the receive folder.
   • Speed per direction: “Auto” – each side measures what IT hears and tells the other how fast to send. Or one of 13
     levels by hand. Error protection next to it: 1/3 (most robust) · 1/2 (default) · 2/3 · 3/4 · 5/6 · Auto.
   • “Quality test”: both sides send probes, measure again and adapt the speed at once – even during a file.

10. Direct link: chat, files and voice messages
   Two Tropfen programs connect by sound – through radios, an audio cable or speaker and microphone – and exchange
   encrypted messages and files in both directions, also both at the same time (full duplex with separate paths).
   Keys: the same keyring on both sides, or the key exchange (X25519 + ML-KEM-768, confirmed with a comparison code).
   Every direction gets its own keys; earlier traffic stays safe (forward secrecy). Like everywhere in Tropfen, every
   block goes through S1 and S2 first, then S3 (SHAKE256 keystream → XChaCha20-Poly1305 → AES-256-CTR, each layer with
   its own session key). An old Tropfen version without these layers is refused (with a hint to update).
   Transfers continue where they stopped: after a disconnect Tropfen sends unfinished files again automatically, and the
   receiver keeps what already arrived (also after a restart, 30 days, folder “.tropfen-teile”).
   🎙 Voice messages (talk key, since 3.9.1):
   • “🎙 Talk (hold)” in the live bar, the Live radio window and the Discord plugin (Live link).
   • Hold it and talk – on release the voice message goes out encrypted. Short tap = start, tap again = send (phones).
     At most 60 seconds.
   • Connected: over the direct link (with confirmation). Not connected but live on: live radio to everyone listening.
   • The other side plays it at once through the normal speaker and keeps it in the receive folder
     (“Sprachnachricht-YYYYMMDD-HHMMSS.wav”). Older versions just receive a normal WAV file.
   • Recorded from the normal microphone (default input), NOT from the radio cable of “Listen from”.
   • Size: about 4 KB per second (8 kHz IMA-ADPCM). At 8 kbit/s, 10 seconds of speech take about 40 seconds.

11. Live radio without a connection and the “Live radio” window
   Without a connection, “Send” broadcasts to everyone listening (encrypted with the keyring and “Up to stage”). Auto
   rate sends a short call with probes first; the receivers measure and answer; then the data follows with the fastest
   safe setting. Receivers confirm (“OK”) or ask for missing packets, which are sent automatically; the sender collects
   the confirmations of all receivers.
   The “Live radio” window (“More…”): devices, level, waiting time, longest transmission, its own “Message:” field
   (same text as the main input field, Enter = send), the log and the direct link with chat, files, talk key, speed and
   error protection.

12. Games, Discord and a virtual cable
   1) “As game microphone…” finds or installs VB-CABLE (from the manufacturer, signature checked) and sets “Send to”
      to “CABLE Input”.
   2) In the game/Discord choose the microphone “CABLE Output”; switch noise suppression, echo cancellation, automatic
      gain and voice activity OFF (“always send”).
   3) To listen: route the game sound to a second virtual cable and choose it under “Listen from” (or “Stereo mix”).
   4) “🧭 Setup help…”: plays two seconds of test tones on “Send to” and listens on a check input (e.g. CABLE Output).
      The result shows level, signal-to-noise ratio, delay and tips. The Discord plugin has the same test.
   5) “▶ Live connect” – the other side (Tropfen app or Discord plugin with Live link) as well.
   Honest note: voice codecs are made for voices. The quality test shows what gets through. Not possible on Android.

13. Sound files: BFSK, OFDM radio modem and channel test
   Output format “Audio WAV” turns a message into sound: the fast OFDM radio modem (recommended; 3 kHz band for radios
   up to about 17 kbit/s, 5 kHz band for cables up to 29.7 kbit/s) or the simple two-tone BFSK (about 1 kbit/s).
   Choose “Speed” (level 1–13) and “Error protection”; “Show details” has every single value. Long messages and files
   run as sessions over many frames and WAV files; missing parts are replaced by any top-up (“Top-up WAV…”).
   The channel test measures a radio or cable path: generate the test WAV, play it over the radio, record it at the
   receiver, “Evaluate channel test…” and “Use recommendation”. With live on, “Quality test (live, automatic)” does all
   of this by itself.

14. Android app
   The Android app is the same Tropfen interface as on the PC, arranged in one column.
   Install: copy the APK to the phone and tap it; allow “install from this source”. A 32-bit APK exists for very old
   phones. Updates install over the old app if they are signed with the same key – otherwise export your keyrings,
   uninstall the old app and install the new one.
   • “Share → Tropfen” from any app (text, pictures, files); .trpf: “Open with Tropfen”.
   • Live radio and direct link through microphone and speaker, a headset or a USB audio interface.
   • Received files are in the folder “Tropfen-Empfang”. The back key closes windows.
   Build it yourself: folder android (LIESMICH_ANDROID.txt) or on Windows “APK_BAUEN.bat” from the package “APK selbst
   bauen”. The APK in the release is built on the own PC and signed with the own Tropfen key – so it installs
   over the old app (GitHub does not build APKs).

15. Discord plugin, web app and browser extension
   Discord plugin (BetterDiscord or Vencord): install with BD_INSTALLIEREN.bat or VENCORD_INSTALLIEREN.bat. 🔒 next to
   the chat box encrypts your messages in this channel; received Tropfen messages are decrypted under the message
   (only for you). The panel offers a keyring per channel, encrypt & send a file, hide a file in an image & send, text
   encryption, search in decrypted messages, device sync, extensions, language and “❓ Help & documentation” (this help).
   📡 Live link works like the live bar of the app (chat, files, talk key, error protection, quality test, setup help).
   Client mods like BetterDiscord and Vencord violate the Discord Terms of Service.
   Web app (https://chaosmax4-hash.github.io/tropfen/ or index.html of the package): runs entirely in the browser, also
   offline, installable on phones; text, files, folders, hide in image, keyrings, one-time QR, sync, extensions, ❓ help
   and 📡 Live – the same sound link as the live bar and the plugin (chat, files, 🎙 talk key, quantum-safe key exchange),
   over speaker and microphone or a virtual cable.
   Discord in the browser (since 3.9.6): with the browser extension, Tropfen starts by itself on discord.com (also ptb./
   canary.) – exactly like the Discord plugin, without BetterDiscord or Vencord: 🔒 next to the chat box, received
   messages and .trpf attachments are decrypted automatically, right-click on 🔒 opens the panel. Keyrings are shared
   with the extension's toolbar window – create once, available everywhere.
   Browser extension (Chrome, Edge, Firefox): lock button on text fields, “🔓 Tropfen” on ciphertext in any page; the
   toolbar window has everything of the web app (📡 Live opens in its own tab – browsers allow the microphone only there).
   Load it once: Chrome/Edge → Extensions → Developer mode → “Load unpacked” → the folder “Browser-Erweiterung” that the
   Tropfen app keeps up to date (chapter 22); Firefox (128 or newer) → about:debugging.
   Everything is on every platform except sound files (WAV, BFSK/OFDM) and the channel test: those are in the PC and
   Android app only. Drive encryption (💽) is in the Windows app only – Android, browsers and Discord cannot mount drives.

16. Extensions and languages
   Extensions are single JSON files (no program code): text snippets (“:greeting” is replaced before encrypting),
   search-and-replace rules before encrypting / after decrypting, and extra languages. App: put them into the folder
   shown by “🧩 Extensions…” and restart; plugin and web app: “🧩 Load extension …”. Format: docs/ERWEITERUNGEN.md.
   Language: “Language: automatic” follows the system (plugin: Discord, web: the browser). German and English are built
   in; anyone can add a language file (template: python tools/i18n_extract.py vorlage).

17. Command line
   tropfen --hilfe shows all commands, for example:
    |  tropfen verschluesseln --stufe 3 --text "…" --bund keys.json
    |  tropfen entschluesseln --eingabe message.wav --bund keys.json
    |  tropfen datei-verschluesseln film.mkv --stufe 3 --bund keys.json
    |  tropfen ordner-verschluesseln photos --bund keys.json
    |  tropfen sync --ordner PATH       /     tropfen selbsttest
    |  tropfen laufwerke                 the “Encrypt drives” window (Windows: as administrator)
    |  tropfen laufwerk-selbsttest       drive self-test with test files only
   Return value 0 = OK, 1 = error, 2 = wrong call, 130 = cancelled.

PART C – WHEN SOMETHING DOES NOT WORK

18. Frequent questions and fixes
   Decrypting fails (“checksum does not match”): both sides need the SAME keyring – compare the fingerprint; was the
      ciphertext copied completely?; with the calendar on, the same date is needed.
   Stage 3 is slow / “needs more memory”: it needs about 450 MiB of free memory and a few seconds; close other
      programs or use stage 2.
   “Ready: … ❌”: a package is missing (chapter 22). The ready-made packages (MSI, dmg, AppImage, APK) contain everything.
   Live does not connect (“no answer”): does the other side have live on? Right devices under “Listen from”/“Send to”?
      “🧭 Setup help…” checks the path. Level ideally −30 … −10 dBFS; filters (noise suppression, echo, automatic gain)
      OFF; radio: VOX on or a longer lead-in, same channel.
   Connection slow or breaking: “Quality test”; speed “Auto”; error protection 1/2 or 1/3.
   Voice message not arriving or silent: is the microphone allowed (Windows/Android privacy settings)? Talk at least
      half a second. Automatic playback needs 3.9.1 on the other side.
   Hidden file not found in an image: the picture was recompressed on the way – send the original file.
   “Tropfen cannot read this picture format here”: on a PC with Python install Pillow (python -m pip install pillow) or
      use a PNG cover picture. The ready-made packages read JPG.
   Android “App not installed”: the new APK has a different signature – export keyrings, uninstall, install.
   Windows SmartScreen warns: “More info” → “Run anyway” (the package is not commercially signed). Check SHA256SUMS.txt.
   Discord plugin shows nothing: reload Discord (Ctrl+R) and switch the plugin on.
   Web app/extension: live hears nothing: the browser must allow the microphone (lock icon in the address bar). That is
   why live opens in its own tab in the extension.
   Do I need the internet? No – everything runs on your device, the web app too once it has been loaded. Only device
   sync uses the network, and it only sends encrypted data.
   Where are my keys? Only on your device (PC/Android: settings folder, browser: storage of the page, Discord: plugin
   data) – unencrypted. Protect the device with a password or screen lock.
   Lost your keyring: then nothing can be decrypted any more – there is no back door. Keep a copy of the keyring file
   (e.g. on a USB stick) or use device sync.
   💽 Drives:
   • “The drive is in use” (when disconnecting or converting): close Explorer windows and programs on that drive. If
     necessary “Disconnect anyway” – unsaved changes in open programs on that drive are lost then.
   • “Windows is still holding on to the Tropfen disk” (when disconnecting): Tropfen then keeps the drive mounted so
     nothing gets lost. Close programs and Explorer windows on it and press “Disconnect” again – if that does not
     help, restart Windows (Tropfen disconnects safely when Windows shuts down).
   • Forgot the password: unlock with the recovery key (48 digits), then under “🔑 Manage keys…” use “Add password…”
     and remove the old password.
   • After a crash or restart the drive is missing: Tropfen → “💽 Encrypt drives…” → unlock. An interrupted encryption
     continues where it stopped.
   • Windows asks “Format disk?”: click NO – that would be the encrypted partition. Tropfen marks its partitions so that
     Windows normally does not show them at all.
   • “⚠ header damaged”: Tropfen keeps two copies. If both are broken: “More → Restore header backup…” with the
     .tlwkopf file and the password. Tropfen first checks that the backup fits exactly this drive and its state (a
     backup from before “Remove Tropfen” is refused).
   • “⚠ file not found”: the container is on a USB stick that is not plugged in, or it was moved. Plug in the stick
     and “⟳ Refresh” – or open the file again and remove the old line via “More”.
   • “iSCSI service: disabled”: Windows key → “Services” → “Microsoft iSCSI Initiator Service” → startup type
     “Manual”.
   • “⚠ already decrypted (hidden)”: “Remove Tropfen” is finished, only the partition type stayed “Tropfen”.
     “More → Show as a normal drive again…” – the data is not changed.

19. Messages and what they mean
   • “S2: checksum (Poly1305) does not match” → wrong master S2, wrong stage or damaged text.
   • “S3: checksum (HMAC-SHA-512) does not match” → wrong master S3/additional key or changed text.
   • “S3: the length matches no S3 format” → probably S2 or S1 text, or incompletely copied.
   • “S2/S3 decrypted correctly, but S1 does not match” → master S1 or calendar is wrong.
   • “OFDM frame found but not decodable: LDPC …” → the signal was too weak for this setting: quality test, more robust
     speed or error protection, check the level.
   • “Session …: n still missing” → load more recordings or ask the sender for a top-up.
   • “Tropfen file: check failed” → wrong keys or damaged file; nothing is written in that case.
   • “Live audio needs sounddevice” → python -m pip install sounddevice (the ready-made packages contain it).

PART D – SECURITY AND TECHNOLOGY

20. Security – what Tropfen protects and what it does not
   • Stages 2 and 3 are real, modern encryption – but only with YOUR OWN random secrets (“Roll” / “Generate everything
     new…”). The default keys are public.
   • The keyring itself is NOT encrypted: keep it safe, never send it openly.
   • No encryption helps against malware on your own device.
   • Drives (💽): XTS-AES-256 protects data on a switched-off or stolen PC or disk – like BitLocker. While a drive is
     mounted, every program on the PC sees the data (as with BitLocker). XTS does not detect targeted changes to single
     sectors (like BitLocker); header and journal are protected with HMAC-SHA-256. The virtual disk is reachable only
     on this PC (127.0.0.1) and only with a random CHAP password that is new for every mount.
   • Radio/sound and Discord are only transport: listeners see ciphertext – and that something was sent.
   • The cryptography is checked against test vectors and between all implementations (Python, JavaScript/WebAssembly),
     but it has not been independently audited. Tropfen comes without warranty (MIT license).
   • Encrypted transmissions are forbidden in amateur radio; PMR446, Freenet and CB data transmissions are restricted
     depending on the country. Observe the encryption laws of the countries where you use Tropfen.
   Quantum computers and new attacks (as of December 2026): NSA and CISA (with Anthropic, Apple, Google, Microsoft
   and others) urged everyone to move to NIST post-quantum algorithms as soon as possible, because new findings weaken
   "some cryptographic systems currently in use" (mainly elliptic curves such as X25519/Ed25519 and RSA; AES-256 and
   SHA-2 are considered unaffected). Where Tropfen stands:
   • Text, files, hidden images, sound files, device sync, one-time QR: symmetric only (XChaCha20-Poly1305, AES-256,
     SHAKE256, HMAC-SHA-512, Argon2id, scrypt) with 256-bit keys – not affected by Shor; Grover leaves 128 bits, which
     is still considered safe. Condition: your own randomly generated secrets.
   • Direct link with the SAME keyring: session keys come from the keyring (symmetric) plus a fresh X25519. If X25519
     falls, the link stays secret; only forward secrecy then depends on the keyring alone.
   • Direct link with KEY EXCHANGE: hybrid X25519 + ML-KEM (FIPS 203), safe as long as either one holds. Since 3.9.2
     Tropfen uses ML-KEM-1024 (NIST level 5, as NSA requires for national security systems) when both sides have 3.9.2
     or newer, otherwise ML-KEM-768. The status line shows which one was used.
   What you can do: update both sides to 3.9.2 · always use stage 3 with your own generated keys · best of all, hand
   the keyring over in person (USB stick, one-time QR with code) – then nothing depends on public-key cryptography ·
   always read the comparison code aloud · replace keyrings that ever travelled over an insecure path.

21. The three stages in detail
   S1 – obfuscation (four internal steps: lexicon, permutation, digraph/calendar, Feistel with 10 rounds/transposition/
        mask). No cryptographic protection – only against casual reading.
   S2 – XChaCha20-Poly1305 with a fresh key per message, derived from master S2 (Argon2id 125 MiB + scrypt 128 MiB +
        HKDF-SHA-512); 8–64 bytes of random padding.
   S3 – high security: SHAKE256, XChaCha20-Poly1305 and AES-256-CTR in series, keys from master S3 + additional key with
        a random salt per message (Argon2id 320 MiB + scrypt + HKDF), HMAC-SHA-512 tag with key commitment, length
        padded to multiples of 256 bytes. If one cipher family breaks, the other two still protect.
   Files (.trpf): blocks of 1 MiB, each authenticated and numbered; stage 3 adds the S3 cascade and an HMAC over the
   whole file. Every format is specified in docs/SPEC.md (with test vectors).

22. Installation and default values
   Ready-made packages without Python: Windows installer (.msi) and portable .zip (64 and 32 bit), macOS (.dmg), Linux
   (.AppImage, .tar.gz), Android (.apk) – github.com/chaosmax4-hash/tropfen/releases, with SHA256SUMS.txt.
   With Python 3.9 or newer: python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow, then
   double-click Tropfen.pyw (or python -m tropfen). Linux may need: sudo apt install python3-tk libportaudio2.
   Always up to date (since 3.9.4): at start and then every 6 hours Tropfen looks for the newest GitHub release,
   downloads it in the background and checks it against SHA256SUMS.txt; only then it is installed silently – MSI and
   portable Windows and the Python version when you quit, the Linux AppImage at once (from the next start), Android at
   the next start (the first time Android asks once), the BetterDiscord plugin replaces itself and reloads, the web app
   always loads the newest version. The browser extension lives in a fixed folder “Browser-Erweiterung” (Python version:
   next to Tropfen.pyw; otherwise %LOCALAPPDATA%\Tropfen\Browser-Erweiterung or ~/.local/share/tropfen/…) which the app
   replaces with the newest version – Chrome/Edge picks it up at the next start; Discord in the browser comes with it.
   macOS and Vencord show a note with a download link.
   Turn it off: “updates”: “aus” in the settings file (plugin: settings). Git working copies are never overwritten.
   Default values (public – replace them!): master S1 A1B2C3D4 · master S2 DULLUNGEN · master S3 DACHADUS · additional
   key ÖLLERS55. Up to stage: 3. Live bar: devices “Standard”, speed “Auto”, error protection 1/2.

PART E – WHAT IS NEW

23. New in 3.9.7 to 3.9.1
   3.9.7: a new row at the top keeps “Encrypt drives…” and “Explorer / right-click…” always visible (the window is
   taller than the screen – scroll with the mouse wheel; the scroll bar is now easy to see in dark mode too). A− / A+
   moved into this row. “Explorer / right-click…”: switch files and folders (“Encrypt with Tropfen”, .trpf) and
   drives (“Tropfen”, .tlw) on and off separately; both are on by default. Windows 11: optionally show Tropfen
   directly in the right-click menu (full menu like Windows 10 instead of “Show more options”; Explorer restarts).
   💽 encrypt drives like BitLocker – whole disks, partitions, USB sticks or container files with XTS-AES-256;
   existing NTFS drives without losing data (in the background, drive stays usable, pause, safe against power cuts),
   48-digit recovery key, several passwords, auto-unlock, remove Tropfen again. Together with BitLocker: Tropfen above
   (container on a BitLocker drive), below (BitLocker on the Tropfen drive) or both. No third-party driver – it uses
   the iSCSI initiator built into Windows. Details in chapter 6.
   3.9.6: Discord in the browser – the browser extension brings Tropfen to discord.com automatically, like the Discord
   plugin (🔒 in the chat, automatic decryption, files, panel, live), without BetterDiscord/Vencord; keyrings shared with
   the extension window. The extension now lives in a fixed folder “Browser-Erweiterung” that the Tropfen app keeps up to
   date – load it once in Chrome/Edge, always current afterwards.
   3.9.5: in the “Live radio” window, “Send message”, “Send file”, “Quality test” and “Cancel sending” at the top now go
   over the direct link when one is connected (before, only a note appeared); messages of the live window are now in
   English too.
   3.9.4: always up to date – Tropfen fetches new versions from GitHub by itself (at start and every 6 hours, in the
   background, only with a matching checksum) and installs them silently on Windows, Linux (AppImage), the Python
   version and Android; the BetterDiscord plugin replaces itself, the web app always loads the newest version (chapter 22).
   3.9.3: every platform now has everything it can have – web app and browser extension with 📡 Live (chat, files,
   🎙 talk key, quantum-safe key exchange) and ❓ Help, the Discord plugin with “❓ Help & documentation”; texts checked
   and extended everywhere (new answers in chapter 18, overview of what is where in chapter 15), missing English
   translations added; “■ Stop” in live ends at once; the APK in the release is built on the own PC only and signed
   with the Tropfen key, so updates install over the old app.
   3.9.2: the direct link key exchange now uses X25519 + ML-KEM-1024 (NIST level 5) when both sides have 3.9.2 – the
   answer to the NSA/CISA call of December 2026 (see chapter 20); this help has a new structure (parts A–E, chapter selection and search, many new chapters); on Android the
   chapter selection jumps to the right place; Discord plugin 1.4.2 keeps the input row of the Live link window visible;
   web app and browser extension now also have 📡 Live and ❓ Help, the Discord plugin has “❓ Help & documentation” –
   all platforms show the same help.
   3.9.1:
   • 🎙 Talk key in live radio (PC, Android, Discord plugin) – voice messages, played automatically (chapter 10).
   • Error protection 1/3 – even more robust than 1/2 (about 2 dB less signal needed).
   • Hide in image: photos (JPG, WebP …) as cover, small pictures enlarged automatically; own button for the cover
     picture in plugin and web app.
   • The Live radio window (“More…”) has its own “Message:” field. Windows installer fixed (the 3.9 MSI was empty).

24. New in 3.9
   Device sync, English interface and help, one-time QR, search index in the plugin, setup help with loop test,
   encrypting folders, hiding files in images, resumable transfers, live radio to many receivers, extensions, web app and
   browser extension, dark mode/contrast/font size, drag & drop, Explorer integration, Android “Share → Tropfen”,
   installers (MSI, dmg, AppImage), updates with checksum.
""".replace("{{VERSION}}", VERSION)
