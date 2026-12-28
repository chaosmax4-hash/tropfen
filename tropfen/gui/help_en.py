"""English help. Same chapters and numbers as the German help (help.py explains the format); one paragraph per line."""
from tropfen.gui.help import fertig

HELP_TEXT = fertig("TROPFEN {{VERSION}} – HELP", "Contents – click a chapter or search above:", r"""
PART A – GETTING STARTED

1. What is Tropfen?
   Tropfen encrypts texts, files, folders and whole drives. Only someone with the same keys can read them.
   You send the result any way you like – as text (Discord, WhatsApp, e-mail, SMS …), as a file, hidden in a photo, as sound, or live over a radio, an audio cable or a voice chat.
   Tropfen comes as:
   • App for Windows, Linux and macOS: everything described in this help.
   • App for Android: the same app on your phone.
   • Discord plugin: for BetterDiscord and Vencord.
   • Web app: chaosmax4-hash.github.io/tropfen, also without internet.
   • Browser extension: for all websites you allow; on discord.com it starts by itself.
   They all understand each other: what was encrypted on the PC opens on the phone, in the plugin and in the browser too.
   The most important thing in one sentence: both sides need the same keyring.
   Tropfen is not a messenger and not a cloud service. It has no server of its own that your texts and files go to; you choose the way they travel. Only encrypted data arrives there: Discord, for example, sees when and how much you send, but not what.

2. Ready in five minutes
   1) Create a keyring: page “Keys” → “New keyring…” → enter a name, for example “Anna”. Tropfen generates all four keys and saves them.
   2) Share it: “One-time QR…” (the phone scans it, you say the code on the phone), “Device sync…” (for your own devices) or “Save to file…” (for example on a USB stick). Meeting in person is safest.
   3) Compare: the fingerprint on the “Keys” page is the same on both sides. Read it to each other.
   4) Write: page “Message” → choose “Anna” at the top → type a text → “Encrypt” → “Copy” → send it.
   5) Read: copy the code you received → “Paste and decrypt”. Tropfen finds the right keyring by itself.
   As long as “Default (publicly known)” is selected, nothing is secret: these keys are part of the program, everyone has them. They are only for trying things out.

3. The pages of the app
   You switch between the pages at the top. The bottom line always says what is happening; longer jobs also show progress, remaining time, “Pause” and “Cancel”.
   • Message: encrypt and decrypt text. Below it, live radio: the direct wire to the other side by sound.
   • Files: encrypt, decrypt and check files and folders, hide them in an image or send them as a sound file.
   • Drives: encrypt hard disks, USB sticks, single folders or container files – like with BitLocker. Drive files (.tlw) work everywhere, on the phone and in the browser too.
   • Keys: create, share and protect keyrings; also the fingerprint and the calendar.
   • Sound: speed and error protection for sound files, channel test, individual values for experts.
   • Settings: security overview, colours, font size, language, updates and extensions.
   • Help: this text.
   Too many buttons? Under “Settings” there is the simple view: only messages, files, drives and keyrings. Whatever you already use stays visible; “Show all functions” is on every page.
   Keyboard shortcuts on the PC (on a Mac Cmd instead of Ctrl):
    |  Ctrl + Enter              Encrypt message
    |  Ctrl + Shift + Enter      Decrypt message
    |  Ctrl + Shift + V          Paste and decrypt
    |  Ctrl + Shift + C          Copy the result
    |  Ctrl + E                  Encrypt file
    |  Ctrl + Shift + E          Encrypt folder
    |  Ctrl + D                  Decrypt file
    |  Ctrl + P                  Check files
    |  Ctrl + N                  New keyring
    |  Ctrl + K                  Go to the keyring selection
    |  Ctrl + 1 to 6             Switch page
    |  Ctrl + L                  Lock Tropfen
    |  Ctrl + Shift + L          Lock all Tropfen drives
    |  Ctrl + plus, minus or 0   Text larger, smaller or normal
    |  F1                        Help
   In the browser and in the Tropfen window in Discord, Ctrl + Enter and Ctrl + Shift + Enter work the same way. There, Alt + 1 to 9 switches the page and Alt + L locks.
   You can set up two keys for all programs: lock everything, and read or encrypt copied text (chapter 17).

4. Words explained
   • Keyring: a set of four keys (master S1, master S2, master S3 and the additional key). Whoever has it can read everything – like a house key.
   • Fingerprint: 16 characters calculated from the keyring. Same fingerprint means same keys.
   • S1, S2, S3: the three layers of encryption. S1 always comes first, then S2, then S3 (chapter 22).
   • Tropfen code: the encrypted text, letters and the digits 2 to 7. Anyone may see it.
   • .trpf: an encrypted file. Name, size and date are stored encrypted inside.
   • .tlw: a drive file, also called container file: a safe in a single file, with folders and files inside (chapter 8).
   • The other side: the person or device you are connected to.
   • Live radio: Tropfen sends and listens directly through the sound card.
   • Direct link: a fixed connection between two copies of Tropfen by sound, with chat, files and voice messages.
   • Comparison code: 6 digits that both sides read out and compare when they connect for the first time.
   • Signature: shows who, of all those with the same keyring, wrote something (chapter 9).
   • ID: 24 characters by which you recognise a signature.
   • Recovery key: 512 characters for emergencies, if a keyring or password gets lost.
   • Emergency card: a sheet of paper with a key on it as a QR code (chapter 9).
   • Hidden compartment: a second, hidden drive in the free space of another one (chapter 8).

PART B – HOW TO

5. Encrypting and decrypting messages
   Encrypt: choose keyring and protection, type the text, press “Encrypt”. Tropfen decrypts the result again right away as a test; only then does it appear under “Result”.
   Decrypt: paste the code and press “Decrypt” – or simply “Paste and decrypt”. If the selected keyring does not fit, Tropfen tries all saved ones and selects the right one. It also recognises by itself how strongly the text was encrypted.
   From other programs on the PC: copy text, then press your key for copied text (chapter 17) or right-click the icon next to the clock → “Read or encrypt copied text…”. A small window reads a Tropfen code right away; it encrypts any other text and copies the code for pasting. On the phone, a tile does this (chapter 15).
   Signature: once you have created one (chapter 9), Tropfen signs every message, except with S1 alone. The recipient then sees below the text who it is really from.
   Protection – this choice is only for messages; files, folders and drives always go through S1, S2 and S3:
   • S1 + S2 + S3 – highest security: the right choice for everything important. Takes a few seconds and about 450 MB of free memory.
   • S1 + S2 – fast and strong: real encryption as well.
   • S1 – disguise only: looks encrypted but does not protect.
   “Encrypt as”: text is the normal case. “Sound file (WAV)” turns it into sound (chapter 14), “Bits (0/1)” is for tinkerers.
   “Valid”: if you like, Tropfen opens the message only up to a certain time, from one hour to 30 days, or only once on each device. This works from S1 + S2 on. To be honest: whoever has read it can still copy it down or photograph it.
   Very long texts from 100,000 characters are better encrypted as a file: as text the result becomes four to seven times as long. More than 16 million characters only work as a file.
   “Open…” opens text files and sound recordings, several at once too. Tropfen also recognises one-time QR links and keyrings when you paste them.

6. Files, folders and images
   “Encrypt file…” takes any type and size. The result is a file ending in .trpf. Name, size, date and type are stored encrypted inside; from outside you only see roughly how big it is. Every file goes through all three layers: first S1, then S2, then S3.
   “Encrypt folder…” packs a whole folder into one .trpf file; if you like, every file is encrypted separately instead. Decrypting restores the folder with all its subfolders. In the browser and in Discord you get it as a ZIP file; in Chrome and Edge “Unpack into a folder…” works too. Beforehand you see how many files there are, how large they are together and roughly how long it takes. Files that another program is holding are listed by name.
   Browsers and Discord take files of any size as well; they read them piece by piece. For the result they need as much free space on the disk.
   “Pause” stops a job for a while, “Continue” carries on exactly there. If encrypting a big file breaks off, even through a crash or a power cut, the beginning stays: encrypt the same file to the same place again and the app continues there. After a break-off, browsers start from the beginning.
   “Decrypt file…” first checks everything, last of all the checksum of the original (SHA-256), and then creates the file with its old name. If something is wrong, you never get half a file. If the name already exists, the existing file stays untouched.
   “Error protection” on the “Files” page puts extra data into the file, as with sound. If something gets damaged on the way or on an old USB stick, Tropfen repairs it by itself when it opens the file. The default is 5/6: the file gets 20 % larger, and in every section of just under 8 MB up to one sixth may be destroyed. 1/3 makes it three times as large, but then two thirds may be missing. It does not apply to hiding in images, sound files and files in the Discord chat.
   “Split into parts” turns one big file into several small ones, for example 20 MB each for Discord or 4 GB each for old USB sticks. To open it, choose any of the parts; the others must be in the same folder. In the Discord chat Tropfen splits files that are too big by itself.
   “For others too…”: several people open the same file, each with their own keyring. Nobody sees who else it is for. At most 128 are possible.
   “Valid” exists for files too: after that, Tropfen no longer opens them, or only once on each device. “Note with it” sends a few words along, the recipient reads them after opening. “Hide size” pads the file a little, by 6 % at most; from the outside, only the rough size of the content can be seen.
   “Delete the originals afterwards”: after encrypting, Tropfen compares every byte with the original. Only if everything matches is the original overwritten and deleted. Traces can still remain on SSDs and USB sticks. If the keyring gets lost, the file is gone for good.
   Changing the keyring: “Re-encrypt files…” and “Re-encrypt a whole folder…” switch existing .trpf files to the keyring selected at the top – for example if someone should no longer have the old one. The old one must still be saved. Copies that others already have can still be read with the old one.
   Faster ways:
   • Drag files or folders onto the window.
   • Windows: right-click → “Encrypt with Tropfen”, double-click on .trpf, “Send to → Tropfen”. Turn it on and off with “Set up right-click…”.
   • Linux: double-click on .trpf and right-click in Dolphin, Nemo and Thunar; in Files (GNOME) and Caja under “Scripts”.
   • macOS: in Finder under “Quick Actions” or “Services”.
   • Android: tap “Share” and then “Tropfen” in another app.
   Hiding in an image:
   • “Hide in image…” → choose the file → choose a photo → save. The result is always a PNG image. Photos that are too small are enlarged; one image holds at most about 14 MB.
   • Open it with “Decrypt file…”: just choose the image.
   • Only send the image in ways that do not shrink it or save it again. Discord delivers the original, many messengers do not – send it “as a file” there.
   • Honestly: the eye sees nothing. But a specialist tool can notice that something is in the image. It cannot read the content.

7. Checking and rescuing files
   “Check files…” on the “Files” page reads .trpf files completely and tries all your keyrings. Nothing is changed. You can choose single files or a whole folder, for example your backup.
   For every file it then says:
   • intact – complete and unchanged, with the keyring that fits.
   • repairable – there are broken places, but the error protection restores everything. “Repair…” writes an intact copy, even without a key.
   • damaged or cut off – how much is lost and how much is still intact.
   • no key fits – the right keyring is missing on this device, or the beginning of the file is broken.
   If a file is signed, it also says by whom.
   “Rescue what is still intact…” writes everything intact into a new file. It is as long as the original but not complete: the broken places are filled with zeros. From a folder, Tropfen gets all intact files out one by one.
   If only a checksum or a length field is broken, or foreign data hangs at the end, nothing of the content is missing: rescuing then turns it into a perfectly normal file again.

8. Encrypting drives and folders – like with BitLocker
   Drive files – everywhere, also on the phone, on the Mac, in the browser and in Discord:
   • “New drive file…” creates one, “Open drive file…” shows what is inside. You can view, take out, put in, rename and delete everything, without administrator rights. The hidden compartment and the recovery key work there too.
   • On the PC the same file can be mounted as a real drive, and you can carry it on a USB stick.
   • Putting files in works with exFAT and FAT32. If it contains NTFS or ext4, you can view and take out.
   • In the browser: Chrome and Edge on the PC save straight into the same file. Other browsers put a new version into the downloads.
   • “Lock and close” also clears away the copies made while viewing.
   USB sticks that were encrypted as a whole on the PC also open on the phone and on the Mac: plug in the stick (on the phone with a USB-C plug or an adapter), then page “Drives” → “Open USB stick…”. Tropfen shows what is on it, just like with a drive file. Android and macOS do not know the encryption and may want to format the stick: always decline that, otherwise everything on it is deleted.
   Mounting drives – on PCs with Windows and Linux. Phones and macOS do not allow programs to do that. Page “Drives” → “Open drives…” shows a separate window; Windows asks for administrator rights.
   The list shows all drives of the PC. Click the right one and then “Encrypt …”. Tropfen never picks one by itself. “Encrypt something new…” offers:
   • Drive: all data is kept. Tropfen encrypts in the background; you can keep working, pause it and even switch off the PC.
   • Folder: it stays where it is. Unlocked you use it as always, locked it is empty.
   • Container file: a file (.tlw) you can use like a USB stick – also on C: and on BitLocker drives.
   • Partition or whole disk from scratch: for example a USB stick. Everything on it is deleted.
   Every sector goes through S1 → S2 → S3. Opening it needs the whole keyring, all four keys. Tropfen does not accept the public default keys here.
   How much? Normally Tropfen encrypts only what is in use and everything new. “The empty space as well” is only needed if you deleted secrets there in the past; on large disks that takes days. Both times are shown beforehand.
   File system: you choose it when setting up a new drive. NTFS is best for Windows; exFAT works on Windows and Linux and is needed for a hidden compartment.
   Extra layers: if you like, Tropfen puts four more methods on top of S3 when setting up (chapter 22). It measures beforehand how fast your PC is with them. This cannot be switched afterwards.
   Condition of the hard disk: Tropfen asks it beforehand how it is doing and warns you if it is failing. In that case, copy everything important to another one first.
   “Gentle conversion” lets other programs go first: the PC stays quick, but it takes longer.
   Recovery key: 512 characters from all alphabets Tropfen knows. You decide where it goes: as a file in a place of your choice, only on the screen, or none at all. Best is a USB stick that is not near the PC. Tropfen saves it before it encrypts anything; if that fails, everything stays as it was. Without the keyring and without this key the data is gone forever.
   In daily use:
   • “Unlock…” opens the drive, “Lock” closes it. If you like, a drive unlocks by itself on this PC. That protects you if the disk is removed – but not against programs running under your account.
   • Keep the window open while something is unlocked; minimised is fine. When you close it or shut down, Tropfen locks everything properly.
   • “Lock open drives by itself” below the list locks them after a while without input, if you like also together with the screen or when the computer sleeps. Drives with open files stay open.
   • “Keys…” adds keyrings, removes old ones and creates a new recovery key.
   • “More” offers what you rarely need: rename, turn on BitLocker on it, remove Tropfen again, back up the header (the drive’s management data) and the log.
   • If the header backup is missing or no longer matches the keys, Tropfen reminds you.
   • In Explorer: right-click a drive or a folder → “Tropfen”. On Windows 11 it is under “Show more options”; if you like, Windows shows the full menu right away.
   Good to know:
   • “In use”: Tropfen shows which programs keep the drive open. Close them and try again. With “Disconnect anyway” unsaved changes in those programs are lost.
   • Before it starts, Tropfen shows the letter, name, size and serial number. If something is to be erased, you type the letter and DELETE. After that it works with exactly this disk only, even if Windows numbers the disks differently in the meantime.
   • If a program holds on to the disk while locking (often one that monitors disks), the drive is closed at once anyway. Tropfen then keeps running for a moment until Windows lets go of the disk.
   • When encrypting a folder, the originals are only deleted after every file has been compared. The locked folder may be renamed and moved, also to a USB stick.
   • Bad places on the disk and power cuts do no harm to the conversion; it continues where it was. Making a backup first is still a must.
   Hidden compartment: in the free space of a drive there can be a second, hidden one with its own keyring. When unlocking, the keyring decides which one opens. If somebody forces you to open the drive, you give them the one for the outside. Nothing says that there is more in it; there is only random data, just like in the rest of the free space.
   1) Create a drive with exFAT and save a few files outside that anyone may see.
   2) “More” → “Create hidden compartment…”: choose the size and a second keyring. Tropfen fills the free space with random data while doing so, which takes a while.
   3) To switch: lock, then unlock with the other keyring.
   • Save only little outside afterwards: the drive shows the space as free and overwrites the hidden compartment when it fills up. If you want to write outside, tick “Protect a hidden compartment in this drive” when unlocking.
   • To be honest: Windows and other programs remember opened files, including those from the hidden compartment. Whoever can copy your drive twice sees where something has changed. And the second keyring should not be saved under a name that gives it away.
   Together with BitLocker: both ways work, a container file on a BitLocker drive or BitLocker on the Tropfen drive. The Windows drive C: itself can only be encrypted by BitLocker.
   Honestly about speed: Tropfen uses three layers and runs outside the Windows kernel. That is usually enough for USB sticks; on fast SSDs BitLocker is much faster.
   Linux: container files and single folders by click, without extra packages. When unlocking, Linux asks for your password. USB sticks and drives encrypted under Windows appear in the list by themselves. Converting whole drives only works on Windows.

9. Keyrings and one-time QR
   Create a separate keyring for every person or group. At the top of the pages “Message” and “Keys” you choose which one applies.
   • “New keyring…” generates all four keys. Generated keys are much better than made-up ones.
   • “Save as…” saves what is currently in the fields. “Delete…” removes the selected one.
   • “Save to file…” and “Load from file…”: the file is not encrypted. Whoever has it can read everything. Keep it like a house key and never send it openly.
   • If the checksum of a file does not match, Tropfen asks before using it.
   • “Bin…”: deleted and overwritten keyrings stay there for another 30 days and can be restored. Every device has its own bin.
   • “Show all…” lists them all, with fingerprint, age and strength. After one or two years a new one is worthwhile; the security overview reminds you.
   • If a keyring still opens a drive, Tropfen warns you before you delete or replace it.
   • “Find matching files…” shows which files and drive files in a folder belong to a keyring. Useful before you delete one.
   • Even with a hundred keyrings, Tropfen finds the right one at once: new keyrings leave an encrypted mark that only those who have them can recognise.
   One-time QR:
   • “One-time QR…” shows the selected keyring as a QR code, valid for 5, 15 or 60 minutes.
   • It comes with a code of 12 characters. Tell it by phone or in person and never send it together with the QR code. A photo of the QR alone is useless.
   • The other phone scans it with its camera; Tropfen opens in the browser. Or you paste the link into Tropfen. Each device accepts it only once.
   Compare the fingerprint afterwards.
   Calendar: the date acts as another secret for S1. Only someone who enters the same date can read. Rarely needed.
   Splitting for emergencies:
   • “Split…” turns a keyring into several parts, for example five, of which three are enough. Give each one to a different person or keep it in a different place. Whoever has too few learns nothing about the keyring.
   • “Rebuild from parts…” restores it as soon as there are enough parts.
   • “Emergency card…” prints a key on paper: the recovery key of a drive, of a folder or of your keyrings, or the parts of a split keyring, each on a card of its own. Use your own printer, not one at the office or in a copy shop.
   • To get it back, a photo or scan of the card is enough: “From photo or scan…” is there wherever Tropfen asks for the key.
   Signature:
   • What for? Whoever has your keyring can read and also write. Only the signature shows which of you it was.
   • Creating one: “Signatures…” → “Create a signature”. From then on Tropfen signs messages and files by itself; the tick box “Sign messages and files” turns it off.
   • The first time, the other person does not know your signature yet. They click “Remember…”, enter a name and compare the ID with you, best by phone.
   • The secret for it stays with you and only gets to your other devices through device sync. When something was signed is what the sender says; Tropfen cannot check it.

10. Protecting keyrings on the device
   Without protection your keyrings are stored readable on the device. “Protect…” on the “Keys” page encrypts them, first with S1, then with S2. You can choose:
   • User account: nothing to type. Protects against other users and if someone removes the disk or copies the folder.
   • Password: once at every start. The stronger protection: as long as Tropfen is not unlocked, nobody gets to the keyrings.
   • Security key (on the PC, in the browser and in Discord): a small key such as YubiKey or Nitrokey. Plug it in, enter the PIN, touch it. On Windows, Windows Hello with face, finger or PIN works too if the PC supports it for this.
   • Fingerprint or face: on the phone from Android 11 on; in the browser and in the Discord plugin if the device supports it. In the plugin, Windows lists the entry under “discord.com”, and it is only valid for Tropfen in Discord.
   • Recovery file: helps if you forget the password or reinstall the system. Put it on a USB stick, not next to the keyrings.
   Several of them work together, and each one then opens on its own. A security key or finger alone is not enough for Tropfen: if it is lost, you could never get in again. That is why a password or a recovery file always goes with it.
   Wrong password? You may mistype three times. After that you have to wait, first 5 seconds, then twice as long each time, 15 minutes at most. This applies to drives as well.
   Tropfen can also lock by itself: chapter 17.
   A locked or deleted keyring is never silently replaced by the public default keys. No encryption helps against malware on your own device.

11. Device sync and pairing devices
   Device sync keeps your keyrings the same on PC, phone, in the Discord plugin and in the browser. They all share one encrypted vault; at the location only encrypted data is visible.
   Setting it up: page “Keys” → “Device sync…” → choose a location and a sync password → “Sync now”.
   Locations:
   • a folder that your cloud program keeps in sync (OneDrive, Dropbox, Google Drive …), or a USB stick – in the app, and on the PC also in Chrome, Edge and Opera.
   • on the phone: a file in your cloud app (Google Drive, OneDrive …) or a folder that Syncthing, for example, keeps in sync. Use the same file “tropfen-sync.trps” as on the PC.
   • a private GitHub gist or a private GitHub repository.
   • your own server on your PC: “Server on this PC…” starts it with one click and fills in everything. Your devices can reach it while Tropfen is running there. At home, the Wi-Fi is enough; over http://, somebody in the same network can read the token but not open the vault. For when you are out and about, Tropfen adds the free program Caddy, which takes care of https://; for that you need your own internet address.
   • your own server on the phone: “Server on this phone…” – in the same Wi-Fi, as long as Tropfen is open there.
   • only as a file: “Save vault to file…” and “Load vault from file…”.
   Pairing another device: “Pair another device (QR)…” shows a QR code with all the details. The other device scans it, you enter the code, done. You do not have to type token and password there. That is exactly why: whoever has both the QR code and the code can get into your device sync. If someone saw both, change the sync password and create a new token. “Renew GitHub token…” opens the right page for that.
   Changes and deletions travel along; for each keyring the most recent change wins. With “sync by itself” this happens at start and after every change. If you changed the same one on two devices, Tropfen tells you; the older version stays in the bin for 30 days.
   Your signature and the signatures you remembered travel along too.
   “Older versions…” shows the last five versions of the vault. If another device deleted or overwrote something, you get it back from there.
   Choose a strong sync password: whoever guesses it and gets to the vault has all your keyrings.

12. Live radio and direct link
   Two copies of Tropfen connect by sound, for example with radios, an audio cable, speaker and microphone, or over a voice chat. Then you can write, send files and record voice messages, all encrypted.
   How it works:
   1) Choose “Listen from” and “Send to”: sound card, radio interface or virtual cable.
   2) Both press “Connect live”. It is also enough if one side connects while the other already has live on.
   3) The first time, a comparison code appears. Read it to each other. If it is the same on both sides: “Code matches”. The new keyring is saved; next time no code is needed.
   4) Write above and press “Send text”. “Send file…” sends files of any size, “Talk (hold)” a voice message: hold, talk, release.
   What arrives appears under “Result”; files are in the receive folder.
   Speed: “Auto” measures by itself, separately in both directions. By hand there are 13 levels. “Error protection” 1/3 is the most robust, 5/6 the fastest. “Quality test” measures again, even in the middle of a file.
   Without a connection, “Send text” goes to everyone who is listening with the same keyring.
   If the connection breaks, Tropfen continues where it stopped next time.
   “More…” shows the big window with chat, history, receive folder and all switches, for example sending and listening at the same time (only with separate paths, such as two cables). If something is stuck, “Record sound…” helps there: a WAV file, left what is heard, right what is sent.
   Honestly about speed: over radios 2 to 12 kbit/s are normal, over cables up to almost 30. One megabyte takes about 20 minutes at 10 kbit/s.
   Legal: encryption is forbidden in amateur radio. For PMR446, Freenet and CB it depends on the country whether data transmission is allowed.

13. Games and Discord: Tropfen as microphone
   For a game or Discord to hear Tropfen, a virtual audio cable is needed.
   1) “Use as game microphone…” finds VB-CABLE or installs it from the manufacturer; the signature is checked. On Linux Tropfen creates a virtual microphone. On the Mac “BlackHole” helps.
   2) In the game or in Discord choose “CABLE Output” as the microphone.
   3) Turn off noise suppression, echo cancellation, automatic gain and voice activation there. Otherwise the sound is destroyed.
   4) “Set up and test…” plays test tones for two seconds and says whether they arrive.
   5) “Connect live” – the other side too.
   To listen, route the game sound to a second cable or use “Stereo mix”. Voice chats are built for voices: it is usually enough for chat and small files, the quality test shows it. This does not work on phones.

14. Sound files and channel test
   Instead of sending live, you can save sounds and play them yourself: page “Message” → “Encrypt as: Sound file (WAV)” → “Encrypt”. “As sound file for radio…” on the “Files” page turns small files into sounds.
   The other side records the sounds as WAV (not as MP3) and opens the recording with “Open…”. Tropfen spreads long transmissions over several files; if something is missing, “Top-up WAV…” sends the rest.
   In the web app, the browser extension and in Discord everything is together on the “Sound” page.
   On the “Sound” page you set speed and error protection. OFDM is fast and robust, BFSK simple and slow (about 1 kbit/s). Both, the bits and the single values for experts exist in the app, in the browser and in Discord.
   Channel test – how to find the right speed without live radio:
   1) “Generate channel test WAV…” and play it over the radio link, at exactly the volume you will use later.
   2) Record it at the receiver as WAV and press “Evaluate channel test…” there.
   3) The recommendation applies to the direction from sender to receiver. “Reply WAV: result + counter-test…” brings it back and tests the other direction at the same time.
   Only analogue links work. Digital radio, telephone, Bluetooth headsets and voice messages in messengers destroy the signal.

15. Android
   The app is the same as on the PC, just arranged from top to bottom. Android cannot mount drives; you open drive files and encrypted USB sticks in Tropfen itself (chapter 8).
   • Installing: download the APK to the phone, tap it and allow “install from this source”. Very old phones need the file with “32bit” in its name.
   • Updates install over the old app. The first time Android asks once.
   • Right inside other apps: copy text, pull the panel down from the top and tap the tile “Copied text”. It reads a Tropfen code right away; it encrypts any other text and copies the code for pasting. This works with every app.
   • Even shorter in many apps: select text and tap “Tropfen” in the menu above it (often behind the three dots). In an input field, your text is replaced by the code at once. From Android 11 on, only apps that allow it show this.
   • “Share → Tropfen” works from any app, with text, images and files.
   • Adding tiles: under “Settings”. The second one, “Lock Tropfen”, locks everything with one tap.
   • For live radio, microphone and speaker, a wired headset or a USB sound card work well.
   • The app follows the phone’s night mode; you can change that under “Settings”.

16. Discord plugin, web app and browser extension
   Discord plugin (BetterDiscord or Vencord):
   • Installing: double-click BD_INSTALLIEREN.bat or VENCORD_INSTALLIEREN.bat; on Mac and Linux the .sh files.
   • Click the lock next to the input field: from then on your messages in this channel go out encrypted. Received messages and .trpf attachments are decrypted automatically, visible only to you.
   • If you sent something openly by mistake, “Delete and send encrypted” appears below it.
   • Under “This channel”, use “Valid” to make new messages disappear by themselves or open only once.
   • Right-click the lock to open the window with the same pages as in the app, plus “This channel” and “Search”.
   • The button with the radio waves opens live radio over the voice channel.
   • The plugin runs inside Discord itself. Only the encrypted text is sent. Technically, though, Discord or another plugin could read what you type into the chat box or see decrypted. For real secrets, write in the Tropfen app and paste only the Tropfen code into Discord.
   • Discord does not officially allow modified clients.
   Web app (chaosmax4-hash.github.io/tropfen):
   • On someone else’s PC: “Settings” → “Save nothing…”. Then everything is only in the memory of this tab and is gone when you close it.
   • Runs entirely in the browser, once loaded also without internet. “Add to home screen” turns it into an app. Under “Settings” you find all downloads there, sorted by device.
   Browser extension (Chrome, Edge, Firefox):
   • On discord.com Tropfen starts by itself, just like the plugin.
   • You allow other websites one by one: open the website, click the Tropfen icon, “Allow on this website”. Then there is a lock on the text fields there.
   • In messengers (WhatsApp Web, Telegram Web, Slack, Teams and others): if the website is allowed, Tropfen messages in the chat appear decrypted by themselves. The lock at the input field opens a separate writing line; the website only gets the ciphertext. If a website changes its layout, this may stop working there for a while; the Tropfen window always works.
   • Write secrets directly in the Tropfen window. A website can read what is in its own field while you type; Tropfen warns you then.
   • Alt + Shift + K opens Tropfen for the selected text or the field you are writing in, even on websites you have not allowed. Right click → “Encrypt/decrypt with Tropfen” does the same.
   • Installing: in the app on a PC, “Settings” → “Browser extension…” shows the folder and every step for Chrome, Edge and Firefox. The app keeps the folder up to date.
   • Without the app: unzip the package from GitHub, turn on “Developer mode” under “Extensions” in Chrome or Edge, then “Load unpacked”.
   What is where?
   • Everywhere: messages, files and folders of any size, pause, splitting, checking and rescuing, changing the keyring, hiding in images, drive files with hidden compartment, keyrings, signatures, one-time QR, device sync, protection with a password, fingerprint or security key, locking with a key or tile, log, simple view, live radio, sound files, BFSK, bits and channel test.
   • Only in the app, on PC and phone: continuing after a crash, running your own sync server. You can use the server from everywhere.
   • Reading and writing right in the chat: in Discord with the plugin, in other messengers with the browser extension, in every program on the PC with the key for copied text, on the phone with the tile “Copied text” or in the menu above selected text.
   • Only on PCs with Windows or Linux: mounting drives, locking whole folders. Converting whole hard disks and USB sticks: only on Windows; they also open on Linux, on the phone and on the Mac. Browsers, phones and macOS do not let programs mount drives.
   • On iPhone and iPad there is the web app.

17. Settings, updates, languages and extensions
   Security: the overview shows at a glance what is fine and what you can still improve, each with a button for it. It also says whether the disk or storage of your device itself is encrypted; a browser may not check that and only tells you where to look.
   Protection while in use:
   • Extra layers: puts four or nine more methods on top of S3 (chapter 22). Off at first.
   • Clipboard: Tropfen removes plain text and keys that you copy with a button again after 40 seconds. You can change the time. Encrypted text stays.
   • Locking by itself: after a while without input, if you like also with the screen or when the computer sleeps. Texts and keys are then hidden. “Lock” at the top right locks at once. This is only really safe with a password (chapter 10).
   • Locking from anywhere: on the PC, Tropfen sits next to the clock; right click → “Lock everything”. You can also choose a key that works in every program. On the phone it is a tile, in the browser extension Alt + Shift + L in any tab, in Discord Alt + L. Tropfen and all Tropfen drives get locked.
   • Copied text: a second key opens a small window in every program that reads or encrypts the text you have just copied (chapter 5).
   • Keep running: if you like, Tropfen stays next to the clock when you close it (on the Mac in the Dock), so that device sync, sync server and key keep working. On Linux the desktop has to show such icons, GNOME with the extension “AppIndicator”.
   • Log: if you like, Tropfen writes down when something was unlocked, synced and deleted, and also which files you encrypted. On its own it records nothing. The log lies encrypted on the device and only works if your keyrings are protected.
   • Screenshots (Windows and Android): the “Keys” page and windows with QR codes or recovery keys are missing from them, also when you share your screen.
   Appearance: light, dark or same as the system; font size, high contrast and the simple view.
   Languages: German, English, Chinese and Japanese. Anyone can add more as a file (docs/ERWEITERUNGEN.md). Tropfen restarts after the change.
   Updates: Tropfen looks for new versions at start and every 6 hours, downloads them in the background and checks checksum and signature. They are installed when you quit, on the phone at the next start. “Check for updates now” checks immediately. You can set it to “only tell me” or “off”. Open drives are never disconnected for an update.
   The signature comes from the author’s own PC. Even someone who takes over the GitHub account cannot slip you anything. On the phone, Android also checks that every update comes from the same author.
   Extensions: small JSON files without program code, for example with text snippets (“:hello” becomes your greeting), with replacements before encrypting and after decrypting, or with more languages.
   Travel mode: “Travel mode…” puts settings, keyrings and updates into a folder next to the program, for example on your USB stick. Nothing of Tropfen stays behind on someone else’s PC. This works with the portable versions (portable zip, AppImage, Mac app). Protect your keyrings with a password first, in case the stick gets lost.
   “For other devices…” opens the page with all downloads: Windows, macOS, Linux, Android, browser and Discord.

18. Command line
   For scripts everything also works without a window. “tropfen --hilfe” shows all commands, for example:
    |  tropfen verschluesseln --text "Hello" --bund Anna     # encrypt a text
    |  tropfen entschluesseln --eingabe message.txt --bund Anna     # decrypt it
    |  tropfen datei-verschluesseln film.mkv --bund Anna     # encrypt a file
    |  tropfen datei-entschluesseln film.mkv.trpf --ordner Videos --bund Anna
    |  tropfen datei-verschluesseln film.mkv --bund Anna --auch-fuer Ben --gueltig-bis 7d     # for two people, for one week
    |  tropfen datei-verschluesseln film.mkv --bund Anna --zusatzschichten alle     # with nine extra layers
    |  tropfen pruefen Backup         # check all .trpf files in it
    |  tropfen reparieren old.trpf   # intact copy from the error protection, without a key
    |  tropfen retten broken.trpf     # rescue what is still intact
    |  tropfen umschluesseln Backup --bund New     # switch files to a new keyring
    |  tropfen bund-aufteilen --bund Anna --teile 5 --noetig 3     # split a keyring
    |  tropfen unterschrift --neu     # create your own signature
    |  tropfen papierkorb             # deleted keyrings
    |  tropfen sicherheit             # security overview
    |  tropfen sync --ordner PATH     # device sync
    |  tropfen sync-server --token GEHEIM     # own server for device sync
    |  tropfen laufwerke              # “Drives” window
    |  tropfen laufwerk-datei liste vault.tlw --bund Anna       # what is in a drive file
    |  tropfen sperren                # lock everything, for example for a shortcut of your own
   “--bund” takes the name of a saved keyring or a file. Without keys Tropfen stops; the public default keys are only available with “--unsicher”. Keys that are easy to guess are also accepted for encryption only with it.
   Never type keys as parameters: they would show up in the process list and in the history. Use the environment variables TROPFEN_MASTER1 to TROPFEN_MASTER3 and TROPFEN_ZUSATZ, or “--fragen”.
   If the saved keyrings are protected with a password, Tropfen asks for it. In scripts it takes the environment variable TROPFEN_TRESOR_PASSWORT.
   Return value: 0 = fine, 1 = error, 2 = wrong call, 130 = cancelled.

PART C – WHEN SOMETHING DOES NOT WORK

19. Frequent questions
   It cannot be decrypted: do both have the same keyring? Compare the fingerprint. Was the code copied completely? If the calendar is on, the date must match.
   S3 is slow or reports too little memory: S3 calculates a lot on purpose and needs about 450 MB of free memory. Close other programs. For messages, “S1 + S2” works too.
   Live does not connect: does the other side have live on? Are the right devices selected under “Listen from” and “Send to”? “Set up and test…” checks the path. Noise suppression and automatic gain must be off.
   The connection is slow or breaks: set the speed to “Auto”, press “Quality test”, use error protection 1/2 or 1/3, check the volume.
   Nothing is found in the image: it was shrunk or saved again on the way. Ask for the original.
   Windows warns when installing: “More info” → “Run anyway”. The package has no purchased signature. You can check it with SHA256SUMS.txt.
   Android says “App not installed”: the new APK has a different signature. Save your keyrings to files, uninstall the old app, install the new one.
   The Discord plugin shows nothing: reload Discord (Ctrl+R) and turn the plugin on in the settings.
   Do I need internet? No. Only device sync and updates use it.
   Where are my keys? Only on your device. As long as “Protect…” is off, readable (chapter 10).
   Keyring lost: then nothing can be decrypted any more, there is no back door. Keep a copy on a USB stick or use device sync.
   Drives:
   • “In use”: close the programs Tropfen shows and try again.
   • Windows asks “Format disk?”: always No. That is the encrypted part.
   • The drive is gone after a restart: open drives and unlock it. An interrupted encryption continues there.
   • Keyring lost: unlock with the recovery key, then add a new keyring under “Keys…” and remove the old one.
   • “Header damaged”: Tropfen has two copies. If both are broken, your backup helps: “More → Restore header backup…”.
   • The hidden compartment no longer opens: too much was saved outside and overwrote it. It cannot be brought back then.
   • “Folder not completely locked yet”: a file was open. Close the program, then “More → Finish locking folder”. Everything is already safe in the container.
   • The conversion was stopped: check cable and power, then “Continue conversion”. If it happens often, the disk may be failing – save your data first.

20. Messages and what they mean
   Many errors have the button “Help on this”. It opens the right chapter straight away.
   • “No keyring fits” or “checksum does not match”: wrong keyring or damaged text.
   • “Too many wrong attempts”: wait a little, then it goes on (chapter 10).
   • “S1 does not fit: the calendar …”: everything else is right, only the date is different from the encryption.
   • “The length does not match any S3 format”: the text is incomplete or was encrypted differently.
   • “OFDM frame found but not readable”: the signal was too weak for this speed. Use a more robust setting and check the level.
   • “… still missing”: load more recordings or ask for a top-up.
   • “Missing: part …”: the file is split. Put all parts in the same folder.
   • “you do not know this signature yet”: the other person has signed. Click “Remember…” and compare the ID together.
   • “expired” or “could be opened only once”: the sender wanted it that way. Ask them to send it again.
   • “The signature is wrong”: do not trust the content. Somebody changed it or took over someone else’s signature.
   • “Not a Tropfen file”: there is nothing from Tropfen in this file, or its beginning is missing.
   • “Tropfen is not allowed to access your files yet” (phone): tap “Allow access”.

PART D – SECURITY AND TECHNOLOGY

21. What Tropfen protects – and what it does not
   Tropfen protects the content of your messages, files and drives if you use your own, generated keys. The methods are well known and proven: XChaCha20-Poly1305, AES-256, Argon2id, scrypt, SHA-3.
   Honest limits:
   • No encryption helps against malware on your device.
   • Others can see that you send something and roughly how big it is – just not what.
   • S1 alone is disguise. S2 and S3 give real protection.
   • Stored messages: whoever steals your keyring later can read old ones too. Create new keyrings now and then. The direct link does not have this problem; it uses fresh keys for every session.
   • Drives: while they are unlocked, all programs on your PC see the content, as with BitLocker. Targeted changes to single sectors are not detected.
   • Deleted files can sometimes be recovered.
   • Memory: while Tropfen is open, keys and texts are there. If it crashes, the system writes no memory content to the disk. In hibernation, however, Windows always does; only shutting down or BitLocker on C: helps against that.
   • The encryption is checked against official test values and between all versions, but not yet by independent experts. Tropfen comes without warranty (MIT licence).
   Quantum computers: messages, files, drives and sync only use symmetric methods with 256-bit keys; these are considered safe even then. The key exchange when connecting live combines X25519 with ML-KEM-1024, the new standard against quantum computers. Handing over the keyring in person remains the safest way.
   The signature is an exception: a large quantum computer could forge it one day, but only if it also has your keyring.
   Mind the laws on encryption in your country.

22. S1, S2 and S3 in detail
   Encryption always happens in this order: S1 → S2 → S3.
   • S1: Tropfen’s own alphabet. Four steps: dictionary (every letter becomes a symbol), permutation, digraphs (every symbol becomes a pair of letters) and a Feistel network with 10 rounds, column transposition and mask. For files and drives it is the real S1 too.
   • S2: XChaCha20-Poly1305. Every message gets its own key, derived with Argon2id (125 MiB) and scrypt (128 MiB). A binding makes sure that every message fits only one single keyring.
   • S3: SHAKE256, XChaCha20-Poly1305 and AES-256 in a row, with a much more expensive key (Argon2id with 320 MiB) from master S3 and the additional key. On top there is a checksum with HMAC-SHA-512. Even if one of these methods were broken, the others would still protect.
   Drives use S1 and XTS-AES-256 twice with separate keys, plus Kalyna, Kuznyechik, SM4 and ARIA with extra layers, also as XTS. The extra key is a word, any file (for example a photo) or empty.
   Extra layers: if you like, four more methods are put on top of S3: Kalyna (Ukraine), Kuznyechik (Russia), SM4 (China) and ARIA (South Korea). Or all nine: also Camellia (Japan), SEED and LEA (South Korea), Serpent (Europe) and Twofish (USA). Each has its own key. If one of them had a back door, the others would still protect you. To be honest: they do not help against a back door in the random number generator, in the key derivation or in the program itself. They apply to messages with S3 and to files; for drives there are the first four. Large files take longer: on a PC, one processor core manages about 50 MB per second with four, about 25 MB with nine.
   Signature: Ed25519 over the content, the time and a binding to the keyring. It is encrypted inside the message or file; from outside nobody sees whether and by whom it was signed.
   Splitting a keyring: Shamir’s method over GF(2^8), with a checksum in every part. Fewer parts than needed reveal nothing, not even mathematically.
   Files for several people: the file gets a random key of its own. For each recipient it is wrapped once inside, encrypted with their keyring, S1 → S2 → S3. Empty places are filled with random data; the number is rounded up to 4, 8, 16 and so on.
   Characters of the recovery key: 639 characters from Latin, Greek, Cyrillic, Arabic, Hebrew, Indian, Chinese and Japanese scripts and symbols; that is about 4772 bits.

23. Installation
   Ready-made packages without Python are at github.com/chaosmax4-hash/tropfen/releases: Windows (.msi or portable .zip), macOS (.zip), Linux (.AppImage, .deb or .tar.gz), Android (.apk). SHA256SUMS.txt contains the checksums.
   With Python 3.9 or newer: “python -m pip install pynacl cryptography argon2-cffi numpy sounddevice pillow”, then double-click “Tropfen.pyw”. Linux may also need “sudo apt install python3-tk libportaudio2”.
   Your settings are in %APPDATA%\Tropfen on Windows and in ~/.config/tropfen on Linux.

24. For experts
   • Formats byte by byte, with test values: docs/SPEC.md.
   • Radio modem, bit rates, required signal-to-noise ratio, key derivation and program structure: docs/TECHNIK.md (German).
   • Your own languages and extensions: docs/ERWEITERUNGEN.md.
   • Default keys, publicly known: master S1 A1B2C3D4, master S2 DULLUNGEN, master S3 DACHADUS, additional key ÖLLERS55.
   • Drive self-test with test files only: tools\laufwerk_selbsttest.bat.

PART E – WHAT IS NEW

25. New in 3.9.7
   • New interface on all devices: clear pages instead of one long window, light and dark, sharp on high-resolution screens, all texts rewritten.
   • Encrypt drives, USB sticks, single folders and container files like with BitLocker, on Windows and Linux. You pick the drive from a list, the used space and everything new gets encrypted, and you decide where the recovery key goes.
   • Hidden compartment: a second, hidden drive in the free space, with its own keyring. Plus extra layers for drives, gentle conversion and a warning when the hard disk is failing.
   • Encrypted folders come out as folders again in the browser and in Discord too.
   • Sound files and the channel test are now in the web app, the browser extension and in Discord as well.
   • Check and rescue files: Tropfen finds damaged .trpf files, names the keyring that fits and gets out what is still intact.
   • Error protection for files: Tropfen repairs broken places by itself when it opens a file, on old USB sticks as well as after an interrupted download.
   • Split files into parts, for example for Discord or email. Switch existing files to a new keyring. Delete originals after encrypting, but only after a comparison byte by byte.
   • One file for several people, each with their own keyring. Plus expiry date, note and hidden size. Messages can disappear by themselves or open only once.
   • Signature: shows who, of all those with the same keyring, wrote something.
   • Extra layers: if you like, four or nine more methods from many countries on top of S3.
   • Split a keyring among several people, for example 3 of 5. Deleted and overwritten ones stay in the bin for 30 days, and device sync keeps the last five versions.
   • If you like, Tropfen locks by itself; it removes secrets from the clipboard and keeps keys out of screenshots.
   • Keyboard shortcuts for everything important (chapter 3).
   • Browser extension: in messengers like WhatsApp Web you read and write right in the chat.
   • Security overview under “Settings” with a button for every improvement.
   • Pair devices with a QR code, without typing token and password.
   • When decrypting, Tropfen tries all saved keyrings and recognises the level by itself.
   • S1 comes first everywhere: messages, files, drives, direct link, device sync and one-time QR. Files, folders and drives always go through all three layers: S1, S2 and S3.
   • Keyrings can be encrypted on the device, with your user account or a password.
   • Unlock with fingerprint, face, Windows Hello or a security key such as YubiKey.
   • Emergency cards on paper: a photo of one brings the key back.
   • Drive files can now be opened and edited on every device: phone, Mac, browser and Discord. Files may be any size there as well.
   • USB sticks that were encrypted as a whole on the PC now also open on the phone and on the Mac.
   • Encrypt and read right inside other programs: on the PC with a key, on the phone with the tile “Copied text” or in the menu above selected text.
   • Locking from anywhere: icon next to the clock, a key that works in every program, and a tile on the phone.
   • Pause for long jobs; in the app it even continues after a crash.
   • Simple view to begin with. If you like, an encrypted log with the recently used files.
   • After three wrong passwords you have to wait. The overview also says whether your disk is encrypted.
   • Tropfen shows which files belong to a keyring and finds the right one at once, even among a hundred keyrings.
   • Device sync through cloud folders in the browser too, on the phone through a file in the cloud app; your own sync server on the phone as well.
   • Your own sync server with one click, with https:// for on the go if you like.
   • Travel mode: Tropfen on a USB stick, without leaving settings on someone else’s PC. In the browser, “Save nothing…” does the same.
   • Chinese and Japanese, including this help.
   • Right-click and double-click also on Linux and macOS.
   • Updates are signed. “Check for updates now” checks immediately.
   • The browser extension only runs on websites you allow.
   Older news: docs/VERLAUF.md (German) and the release page on GitHub.
""")
HELP_TEXT_EN = HELP_TEXT                                  # (Name aus älteren Fassungen)
