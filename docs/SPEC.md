# Tropfen – Format Specification (app 3.9.7)

This document describes every byte format Tropfen writes, so that independent implementations can interoperate.
Reference implementations: Python `tropfen/` (app, PC + Android) and JavaScript/WebAssembly `discord/src/`
(Discord plugin, web app, browser extension). **Test vectors:** [`tests/vectors/tropfen-vectors.json`](../tests/vectors/tropfen-vectors.json)
— an implementation is compatible when it passes all of them (`discord/test/vectors.mjs` shows how).

Status: not independently audited. Keywords MUST/SHOULD as in RFC 2119.

## 1. Notation and primitives

| Symbol | Meaning |
|---|---|
| `a ‖ b` | concatenation |
| `lp(x1, …, xn)` | length-prefixed concatenation: for each part `u32_be(len(xi)) ‖ xi` |
| `nfkc(s)` | UTF-8 of the Unicode NFKC normalisation of `s` |
| `HKDF(ikm, salt, info, n)` | HKDF (RFC 5869) with HMAC-SHA-512 |
| `XC(k, nonce24, aad)(m)` | XChaCha20-Poly1305 (IETF, 24-byte nonce), ciphertext ‖ 16-byte tag |
| `AESCTR(k, iv16)` | AES-256-CTR, 128-bit big-endian counter starting at `iv16` |
| `SHAKE256(x, n)` | n output bytes |
| `Q32(b)` | QWERTZ32 text encoding, §3 |
| `u32_be`, `u64_be` | unsigned big-endian integers |

## 2. Key derivation

### 2.1 Chain (`_kdf_chain`)
```
chain(secret, salt, label, (t,m,p), (N,r,p')) =
  a = Argon2id(password = lp(label, secret), salt, t, m KiB, p, 64 bytes)      (version 0x13)
  s = scrypt(password = lp(label, a, secret), salt, N, r, p', 64 bytes)
  return HKDF(a ‖ s, salt, "Tropfen3/kdf|" ‖ label, 64)
```

### 2.2 Root keys for S1 and S2 (deterministic)
```
root1 = chain(nfkc(m1), SHA-256("Tropfen3/S1/salt")[0:16], "Tropfen3/S1", (2, 128000, 4), (2^17, 8, 1))
root2 = chain(nfkc(m2), SHA-256("Tropfen4/S2/salt|" ‖ lp(nfkc(m1)))[0:16], "Tropfen4/S2", (2, 128000, 4), (2^17, 8, 1))
        (3.9.7: messages of generation 4, files version 3, fingerprint and live link)
root2₃ = chain(nfkc(m2), SHA-256("Tropfen3/S2/salt")[0:16], "Tropfen3/S2", (2, 128000, 4), (2^17, 8, 1))
        (read only: messages of generation 3 and files version 1 and 2, written up to 3.9.6)
```
`m1`, `m2` = Master S1, Master S2. The salt of `root2` depends on Master S1, so it differs from keyring to keyring without
any extra data to exchange: one precomputed list of common passwords no longer fits every user, and a guess needs both
masters together. It is still the same for every message of one keyring (the per-message nonce separates the messages), so it is
no substitute for strong secrets. `root1` keeps a fixed salt, because stage 1 has no other input (S1 alone is not encryption).

### 2.3 S3 secret and per-message keys
```
extra  = parse_extra(zusatzschluessel)   // §2.4, may be absent
secret = SHA-512("Tropfen3/S3/secret|" ‖ lp(nfkc(master3), (0x01 ‖ extra) if extra else 0x00))
okm    = chain(secret, salt32, "Tropfen3/S3", (4, 327680, 4), (2^17, 8, 1))
k(lab, n) = HKDF(okm, salt32, S3_CONTEXT ‖ "|" ‖ lab, n)
k_aead = k("aead",32), k_shake = k("shake",32), k_aes = k("aes",32), k_mac = k("mac",64)
S3_CONTEXT = "Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256"
```

### 2.4 Additional key ("Zusatzschlüssel")
Always 64 bytes or absent. Empty = absent; `hex:` or `datei:` (case-insensitive) followed by exactly 128 hex digits
(whitespace ignored) = those bytes (`datei:` is the SHA-512 of a file, computed by the app); any other text =
`SHA-512("Tropfen3/S3/zusatz|" ‖ nfkc(text))` (the untrimmed text). See `tropfen/core/keys.py: parse_extra`.

## 3. QWERTZ32
Alphabet `qwertzuiopasdfghjklyxcvbnm234567` (index = value). Bytes are read as one big-endian bit string, zero-padded
on the right to a multiple of 5 bits, and written 5 bits per character. No padding characters. Decoders SHOULD accept
upper case and ignore whitespace.

## 4. Text messages

A message is encoded with S1, then optionally wrapped by S2, then optionally by S3 ("Bis Stufe" = highest stage).
Input is at most 16,000,000 characters and must not contain lone surrogates (U+D800–U+DFFF); implementations MUST refuse
them with an error instead of writing U+FFFD (that would silently change the text or, in a master, the keys).

### 4.1 S1 – obfuscation layer (deterministic)
S1 maps text to text in four keyed steps derived from `root1` (§2.2) and, if the calendar is active, the day number:
1a lexicon (letters/digits → symbol alphabet, shift marker for upper case), 1b keyed permutation of the symbol alphabet,
1c keyed digraph substitution (calendar-dependent), 1d keyed 10-round Feistel network, columnar transposition and mask.
All keyed choices come from `KeyStream = SHAKE256(context ‖ label ‖ key ‖ counter)`. S1 alone is **not** encryption.
The normative definition is `tropfen/core/s1.py` (and `discord/src/core.js`, byte-identical); the deterministic
vectors in the test file (`"deterministic": true`) fix every detail.

### 4.2 S2
Generation 4 (written since 3.9.7):
```
r       = random 22 bytes
nonce   = r ‖ SHA-256("Tropfen4/S2|Nonce|" ‖ r)[0:2]                                    (24 bytes, the last 2 mark the generation)
key     = HKDF(root2, nonce, S2_CONTEXT ‖ "|msg", 32)
binding = HKDF(root2, nonce, S2_CONTEXT ‖ "|bindung", 32)
payload = 0x04 ‖ binding ‖ pad_len ‖ random(pad_len) ‖ UTF-8(S1 text)        pad_len = smallest value ≥ 0 with len(payload) ≡ 0 (mod 64)
raw2    = nonce ‖ XC(key, nonce, aad = S2_CONTEXT)(payload)
S2_CONTEXT = "Tropfen4/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)|Bindung"
output  = Q32(raw2)            (if S2 is the highest stage)
```
Decoders MUST compare `binding` in constant time and refuse the message if it differs: Poly1305 alone does not commit to the
key, so someone who knows two keyrings could build one message that opens differently with each of them
(`tests/test_s2v4_397.py` builds such a message). The binding is inside the ciphertext on purpose – under S3 nothing about
Master S1 or S2 can be tested before S3 is opened.

Generation 3 (3.0 to 3.9.6, MUST still be read, MUST NOT be written): random 24-byte nonce, `root2₃`,
`S2_CONTEXT₃ = "Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"`, `payload = 0x03 ‖ pad_len ‖ random(pad_len) ‖
UTF-8(S1 text)` with `pad_len ∈ [8, 64]`. If the nonce does not carry the mark, the message is of generation 3; if it does, try
generation 4 first (an old nonce carries it by chance in 1 of 65,536 cases).

### 4.3 S3
```
inner  = raw2 (§4.2)
salt32, nonce24 random; keys from §2.3
body   = "T3" ‖ u32_be(len(inner)) ‖ inner ‖ zero bytes up to a multiple of 256
c1     = body XOR SHAKE256("Tropfen3/S3/shake|" ‖ k_shake ‖ nonce, len(body))
c2     = XC(k_aead, nonce, aad = S3_CONTEXT ‖ salt)(c1)
c3     = AESCTR(k_aes, nonce[0:16])(c2)
tag    = HMAC-SHA-512(k_mac, S3_CONTEXT ‖ salt ‖ nonce ‖ c3)[0:32]
raw3   = salt ‖ salt ‖ salt ‖ nonce ‖ tag ‖ c3
output = Q32(raw3)
```
A valid S3 length satisfies `len(raw3) = 152 + 16 + 256·k`. Decoders take the bitwise majority of the three salt copies
and SHOULD reject (before running Argon2id) when the copies differ in more than 96 bits. Random data differs in about 384
bits, so three matching copies also *identify* S3: if such a text fails, decoders report the S3 error and do not try S2 or
the 2.x format. A valid S3 tag means that the inner bytes are S2 of the same generation, and a valid S2 tag that the inner
text is S1 of the same generation. The 2.x format (read only, desktop app) is tried only for masters of up to 4096
characters, because its key derivation grows with the length of the master.

### 4.4 S1 for data (`S1-Daten`, 3.9.7)
Binary data has no words, but it gets the same four S1 steps as text, on bytes and length-preserving (a drive sector
stays 512/4096 bytes). Used by `.trpf` version 3 (§5), the live link (§7a), Tropfen drives format 2, the sync vault
version 2 (§7) and the one-time QR version 2 (§8). Up to 22 Dec 2026 these places had only a keystream or an XTS layer
called "S1". Reference: `tropfen/core/s1daten.py` = class `S1Daten` in `discord/src/core.js`; vectors:
`tests/vectors/s1daten.json`.
```
KS(key, label)   = SHAKE256("Tropfen3/KeyStream|" ‖ lp(UTF-8(label), key) ‖ u64_be(j), 272) for j = 0, 1, …  (concatenated)
randbelow(n)     = next 4 bytes as u32_be v; repeat while v ≥ 2^32 − (2^32 mod n); return v mod n
shuffle(x)       = for i = len(x)−1 … 1: j = randbelow(i+1); swap x[i], x[j]
ALPHABET         = the 256 characters of ALPHABET_DATEN (40 S1 symbols, QWERTZ, A–Z0–9, then Hiragana, Katakana,
                   Cyrillic, Hebrew, Devanagari, Arabic, Chinese in turn); order is part of the format
LEX[b]           = rank of ALPHABET[b] when the 256 characters are sorted by code point                    (1a)
sub(label)       = HKDF(root, "Tropfen3.9.7/S1-Daten", lp("Tropfen3.9.7/S1-Daten", label, context), 32)
P = shuffle([0…255]) with KS(sub("1b-perm"), "")                                                        (1b)
D = shuffle([0…255]) with KS(sub("1c-digraph"), "")   d = D[x] = two letters of "qwertzuiopasdfgh" (hi, lo nibble)  (1c)
F[r][x] = randbelow(16) for r = 0…9, x = 0…15, in this order, from KS(sub("1d-feistel"), "")
T[b] : d = D[P[LEX[b]]]; (L, R) = (d >> 4, d & 15); 10 times (L, R) = (R, (L + F[r][R]) mod 16); T[b] = L·16 + R  (1d)
encrypt(data, section), n = len(data), n = 0 → empty:
  y    = T applied to every byte
  ks   = KS(sub("1d-transpo"), "abschnitt=" ‖ hex(section) ‖ "|n=" ‖ decimal(n));  cols = 5 + ks.randbelow(8)
  perm = shuffle([0…cols−1]) with ks;   z = for c in perm: y[c], y[c+cols], y[c+2·cols], …            (transposition)
  m    = KS(sub("1d-mask"), "abschnitt=" ‖ hex(section)), first n bytes
  out[i] = ((z[i] >> 4) + (m[i] >> 4)) mod 16 · 16 + ((z[i] & 15) + (m[i] & 15)) mod 16                (mask per nibble)
decrypt: subtract the mask per nibble, undo the transposition, apply the inverse table T⁻¹
```
`hex` is lower case. Like text S1 it has no tag of its own: a guess for the S1 key can only be checked after S2 (and S3)
are opened. Each use has its own root, context and section, so every block, sector and message gets its own
transposition and mask:

| Use | root | context | section |
|---|---|---|---|
| `.trpf` v3 | k1 (§5) | `"Tropfen3.4/Datei/S1-Daten"` | `u64_be(block index)` |
| live link | k1 of the direction (§7a) | `"Tropfen3.9.7/Direktverbindung/S1-Daten"` | nonce of the block |
| drive format 2 | key 1 (64 bytes) | `"Tropfen-LW/S1-Daten"` | `u64_be(sector number)` |
| sync vault v2 | k1 (§7) | `"Tropfen/sync2"` | nonce |
| one-time QR v2 | k1 (§8) | `"Tropfen/qr2"` | nonce |

## 5. File container `.trpf`
Like messages, files ALWAYS go through S1 and S2 first and only then S3: stage 2 = S1 + S2, stage 3 = S1 + S2 + S3.
Version 3 (Tropfen 3.9.7 from 22 Dec 2026) uses the real S1 for data (§4.4). Version 2 (S1 only as a keystream) and
version 1 (3.4–3.9.6, no S1 layer) MUST still be read and MUST NOT be written.
```
head = "TRPF" ‖ version(0x03) ‖ stage(2|3) ‖ flags(bit0 = zlib per block) ‖ 0x00 ‖ u32_be(chunk = 1 MiB) ‖ n2(24)
       ‖ n1(24)                                   (version 1: no n1)
       [stage 3: salt3(32) ‖ n3(24)]
hh   = SHA-512("Tropfen3.4/Datei/head|" ‖ head)[0:32]
aad(i, last) = hh ‖ u64_be(i) ‖ (0x01 if last else 0x00)
k1   = HKDF(root1, n1, "Tropfen3.4/Datei/S1", 32)          (versions 2 and 3)
k2   = HKDF(R, n2, "Tropfen3.4/Datei/S2", 32)              R = root2 in version 3, root2₃ in versions 1 and 2
bind = HKDF(root2, n2, "Tropfen3.4/Datei/Bindung", 32)     (version 3 only)
stage 3: (ka, ks, kx, km) = §2.3 keys with salt3; each sub-keyed:
       k_aead = HKDF(ka, n3, "Tropfen3.4/Datei/S3|aead", 32), k_shake = …"|shake",32, k_aes = …"|aes",32, k_mac = …"|mac",64
block i (plaintext p, already zlib-compressed if flag set):
       version 3: p = S1-Daten(k1, "Tropfen3.4/Datei/S1-Daten").encrypt(p, u64_be(i))            (S1, §4.4)
       version 2: p = p XOR SHAKE256("Tropfen3.4/Datei/S1|" ‖ k1 ‖ n1 ‖ u64_be(i), len(p))      (read only)
       version 3, block 0 only: p = bind ‖ p                    (key binding, checked before anything else is used)
       c = XC(k2, n2[0:16] ‖ u64_be(i), aad(i,last))(p)
       stage 3: d = c XOR SHAKE256(k_shake ‖ n3 ‖ u64_be(i), len(c))
                e = XC(k_aead, n3[0:16] ‖ u64_be(i), aad(i,last))(d)
                c = AESCTR(k_aes, SHA-256(n3 ‖ u64_be(i))[0:16])(e)
file = head ‖ for each block: u32_be(len(c)) ‖ c ‖ u32_be(0) ‖ [stage 3: HMAC-SHA-512(k_mac, "Tropfen3.4/Datei/mac|" ‖ head ‖ all records ‖ u32_be(0) ‖ u64_be(n_blocks))[0:32]]
```
Text S1 works on words and characters; for files the same four steps work on bytes (§4.4). The S1 layer
deliberately has no tag of its own: a guess for Master S1 can only be checked together with Master S2 (and after S3 is
opened). In version 3 a wrong Master S1 already fails at S2, because `root2` depends on it; in version 2 all tags verify
but block 0 is not valid JSON – decoders then report "Master S1 wrong".

Block 0 is the metadata, JSON (UTF-8) padded with spaces to a multiple of 64 bytes:
`{"name", "size", "mtime", "typ", "komprimiert"}` plus optional `"ordner": true, "dateien": n` (3.9). Blocks 1… carry
the file in 1 MiB pieces; the `last` bit marks the final block (block 0 when the file is empty). Decoders MUST verify
every tag, the final `last` flag, the total size, the stage-3 HMAC and that nothing follows the end.

**Folders (3.9):** the payload is a POSIX/PAX tar stream (UTF-8 names) of the folder; metadata `name` ends in `.tar` and
`ordner` is `true`. Readers that do not support folders simply produce the `.tar` file.

## 6. Keyring (`.json`)
```json
{"format":"Tropfen-Schluesselbund","version":4,"erstellt":"ISO-8601","s1_master":"…","s2_master":"…","s3_master":"…",
 "s3_zusatzschluessel":"…","kalender":null|{"aktiv":bool,"datum":"TT.MM.JJJJ"},"audio":null|{…},
 "fingerabdruck":"XXXX-XXXX-XXXX-XXXX","name":"optional","pruefsumme":"16 hex"}
```
The file field `fingerabdruck` is a fast **check value** (unchanged since 3.0, used to detect damaged files):
`upper(hex(SHA-256("Tropfen3/fingerprint|" ‖ lp(nfkc(m1), nfkc(m2), nfkc(m3), extra or "")))[0:16])` in groups of 4.
It sits next to the secrets themselves, so it reveals nothing extra – but it is never **shown** to users (since 3.9.7,
review item E4: a value people read aloud must not be a fast hash). The **fingerprint** shown for comparing is derived
from the slow chain:
```
root        = HKDF(root1 ‖ root2 ‖ S3secret(m3, extra), salt = "Tropfen3.5/Direktverbindung",       (§2.2, 2.3)
                   info = "Tropfen3.5/Direktverbindung|root", 64)
fingerprint = upper(hex(HKDF(root, salt = "", info = "Tropfen3.5/Direktverbindung|kennung", 8))) in groups of 4
```
(The same value was called "Kennung" in the live link up to 3.9.6. Test vectors: `fingerprint_slow`.)
`pruefsumme = hex(SHA-256("Tropfen3/bundle|" ‖ canonical JSON of all other fields))[0:16]`, canonical = sorted keys,
separators `,` `:`, non-ASCII unescaped. Numbers are written as Python's `json` does (`750.0` stays `750.0`, `1e100` becomes
`1e+100`, integers stay exact); a JavaScript reader must keep the int/float distinction of the file (see `pyJsonLesen`).
Version 3 files use `s3_passphrase` and a bare-hex additional key.
Readers (3.9.7): a wrong `pruefsumme` or check value is **not** accepted silently – the user must confirm (command line:
`--unsicher`). `aktiv:true` with an empty date and any lone surrogate anywhere in the file are errors.

## 7. Device sync vault (`tropfen-sync.trps`, 3.9)
```
head = {"format":"tropfen-sync","v":2,"kdf":"argon2id","t":3,"m":262144,"p":1,"salt":B64(16 bytes)}   (m = 65536 before 3.9.7)
K    = Argon2id(NFKC(password) UTF-8, salt, t, m KiB, p, 32)
k2   = HKDF(K, salt, "Tropfen/sync2/S2", 32)      k1 = HKDF(K, salt, "Tropfen/sync2/S1", 32)
ct   = XC(k2, nonce24, aad = canon(head))(S1-Daten(k1, "Tropfen/sync2").encrypt(zlib(canon(state)), nonce24))   (§4.4)
       version 1 (read only): ct = XC(K, nonce24, aad = canon(head))(zlib(canon(state)))
file = canon(head ∪ {"nonce":B64(nonce24),"ct":B64(ct)}) ‖ "\n"
state = {"items": {ID: {"k":"bund","name":…,"bund":{keyring JSON without pruefsumme},"t":ms,"dev":"16 hex","del":false}
                  | {"k":"bund","name":…,"t":ms,"dev":…,"del":true}}}
ID   = "bund:" ‖ hex(SHA-256(UTF-8(lower(clean_name(name)))))[0:16]
```
`canon` = JSON with sorted keys, no whitespace, non-ASCII unescaped. Merge: for each ID keep the entry with the larger
`(t, dev)`; deletions travel as tombstones. `t` is an integer from 0 to 253402300799999 (year 9999), other entries are
ignored. A device's own change or deletion gets `t = max(clock, t of the version it last merged + 1)` (hybrid clock, 3.9.7):
a device whose clock is far ahead no longer wins against changes made after its version was seen, and one whose clock is
behind does not lose its own changes. A local keyring file that exists but cannot be read is left out of the state – never
written as a tombstone – and is kept as `….beschaedigt-DATE-…` when the merged state restores it. Readers MUST check the header BEFORE running the KDF (3.9.7, E3):
`1 ≤ t ≤ 6`, `8192 ≤ m ≤ 524288`, `1 ≤ p ≤ 4`, `t·m ≤ 786432` – anything else is refused without computing. A NEW vault
is only created with a password of at least 50 bits (estimated like the strength meter; e.g. 5 random words).
Storage: a cloud-synced folder (plus conflict copies `tropfen-sync*.trps`), a secret GitHub gist (file `tropfen-sync.trps`),
a file in a private repository, or an HTTP server (`GET`/`PUT` with `ETag`/`If-Match`, see `tools/sync_server.py`).

## 7b. Saved keyrings on the device ("Schützen…", 3.9.7)
Optional. App (PC, Android): files next to `einstellungen.json`; plugin, web app and extension: entries of their storage.
```
K         = 32 random bytes (the vault key)                 id = 32 hex digits
tresor.json = {"format":"tropfen-tresor","v":1,"id":id,"probe":hex(HKDF(K, id, "Tropfen/Tresor/Probe", 16)),"schloesser":[…]}
              each lock holds K, any ONE of them opens the vault:
  {"art":"konto","dienst":…,"daten":…}     protected by the operating system: "dpapi" (entropy "Tropfen-Tresor|" ‖ id),
                                           "keychain", "secretservice", "android" (AES-256-GCM key in the Android Keystore),
                                           "discord" (safeStorage of the Discord app, text "Tropfen-Tresor|" ‖ id ‖ "|" ‖ B64(K))
  {"art":A,"kdf":"argon2id","t":3,"m":262144,"p":1,"salt":B64(16),"nonce":B64(24),"ct":B64(48)}     A = "passwort" | "wiederherstellung"
       kek = Argon2id("Tropfen/Tresor/" ‖ A ‖ "|" ‖ secret, salt, t, m KiB, p, 32)     secret: NFKC(password) or the 512 characters (NFC)
       ct  = XC(HKDF(kek, salt, "Tropfen/Tresor/Schloss/S2", 32), nonce, aad = id ‖ "|" ‖ A)(
             S1-Daten(HKDF(kek, salt, "Tropfen/Tresor/Schloss/S1", 32), "Tropfen/Tresor/Schloss").encrypt(K, nonce))        (§4.4)
secret file (.trpk) = "TRPK" ‖ 01 ‖ nonce(24) ‖ XC(HKDF(K, id, "Tropfen/Tresor/S2", 32), nonce, aad = "Tropfen/Tresor/Datei|" ‖ kind)(
                      S1-Daten(HKDF(K, id, "Tropfen/Tresor/S1", 32), "Tropfen/Tresor").encrypt(content, nonce))     kind = "bund" | "auto" | "sync"
file name of a keyring = "p_" ‖ hex(HMAC-SHA-256(HKDF(K, id, "Tropfen/Tresor/Namen", 32), casefold(name)))[0:24] ‖ ".trpk"
plugin/web entries     = {"trpk": B64(secret file)} for "keyrings" (kind "bund") and "sync" (kind "sync"); entry "tresor" = tresor.json
```
Readers check the KDF values BEFORE computing (`1 ≤ t ≤ 6`, `8192 ≤ m ≤ 524288`, `1 ≤ p ≤ 4`). New passwords need at least
50 bits; one lock of kind "konto" or "passwort" must remain. The recovery key uses the 639-character alphabet of the drives.
Switching on writes the locks first, then every secret: encrypted, read back, compared, and only then the readable version is
deleted; switching off works the same way backwards and removes `tresor.json` last, so an interruption at any point is
finished by the next opening. While locked, nothing is written (never readable data over encrypted data), the device sync does
not run (a locked keyring is not a deleted one), and nothing falls back to the public default keys. K stays in memory only;
the browser extension keeps it in `chrome.storage.session` until the browser closes.

## 7a. Live link handshake (3.9.7, informative)
Frames: `"TL" ‖ 0x02 ‖ kind ‖ flags ‖ link_id(4) ‖ seq(u16) ‖ rest(u16, 1/10 s) ‖ body ‖ tag(16)`.
Since 3.9.7 (review item E2) nothing that depends only on the keyring goes over the air (no ID, no static MAC), so a
recording gives no way to test password guesses. A shared keyring is recognised with **CPace** (draft-irtf-cfrg-cpace,
group X25519, hash SHA-512, test vector B.1 reproduced bit for bit):
```
PRS = HKDF(root, "", "Tropfen3.9.7/Direktverbindung|cpace-prs", 32)          root as in section 6
CI  = "Tropfen3.9.7/Direktverbindung/CPace"      sid = link_id ‖ nonce_A
G   = calculate_generator(SHA-512, PRS, CI, sid)  (DSI "CPace255", Elligator 2 with Z = 2, RFC 9380 6.7.1)
CONNECT body = nonce_A(16) ‖ X25519(ya, G)(32) ‖ X25519(xa, 9)(32) ‖ zlib(JSON meta)      tag = 16 zero bytes
               meta: v, p, probe, kex, kem, kem1024, duplex, stufen, pub, schichten = 2, pake = 1, [modus = "kex"]
ACCEPT body  = nonce_B(16) ‖ Y_B(32) ‖ u16 len ‖ zlib(JSON meta incl. modus, schichten, pake) ‖ [ML-KEM key]
               psk: Y_B = X25519(yb, G_B), K = X25519(yb, Y_A);  kex: Y_B = X25519(xb, 9), K = X25519(xb, X_A)
k1 = session(HKDF-SHA-512(ikm = (root if psk) ‖ K, salt = transcript(CONNECT, ACCEPT)))   tag = HMAC(k1.mac_B→A)[0:16]
```
B answers "psk" when neither keyring is public and A did not ask for an exchange; A verifies the ACCEPT tag. A wrong
tag means a different keyring: with the exchange allowed A calls again with `modus = "kex"` (X25519 + ML-KEM, 6-digit
comparison code), otherwise both sides stop with a REJECT (`8 zero bytes ‖ zlib(JSON {"grund", "pake": 1})`).
An active caller can test exactly one password per call (PAKE property); a passive listener none.

## 7c. Signed updates (3.9.7)

The release asset `UNTERSCHRIFT.txt` is the list of packages signed on the author's PC (`android/selbst-bauen/Unterschreiben.java`)
with the RSA-3072 key of the Android app (certificate SHA-256 `881d50ad…5d0d9c`); the private key is never on GitHub.

```
# Tropfen-Unterschrift v1
# Version 3.9.7
# Commit <40 hex>
# Stand 2026122214  <file name>
<sha256>  <file name>
…
# Unterschrift RSA-3072 SHA-256
<Base64 of the signature>
```

Signed message: all bytes before the line `# Unterschrift …` (UTF-8, LF). RSASSA-PKCS1-v1_5 with SHA-256, e = 65537; the verifier
builds the whole expected block and compares it. The first line separates these messages from APK signatures made with the same key.
The version line must match the release tag. Unknown lines are ignored, anything after the signature is an error.

Updaters (app, plugin, extension folder) take SHA-256 and `Stand` only from this list. An installation that has seen one valid
signature never installs unsigned files by itself again; until then `SHA256SUMS.txt` alone is accepted. If a file on GitHub is
newer than the signed list, the updater waits. APKs are not listed: Android itself refuses an update signed with another key.

Before signing, the tool requires GitHub's build provenance (Sigstore) for every file: certificate chain to the pinned Sigstore
root, signing time inside the certificate's lifetime, this repository, workflow `pc-pakete.yml` or `release.yml` on `main` or the
release tag, GitHub-hosted runner, file name, SHA-256, and exactly the commit that is in the local `src.zip`. The Rekor inclusion
proof is not checked. Test cases: `tests/vectors/unterschrift397.json`.

## 8. One-time QR (keyring transfer, 3.9)
A static QR code (byte mode, error correction M; `tropfen/data/qr.py` = `discord/src/qr.js`, identical matrices) whose text is
```
https://chaosmax4-hash.github.io/tropfen/#qr1=<base64url(zlib(canon(body)))>          (no padding)
body = {"v":2,"id":hex(12 random bytes),"exp":unix seconds,"s":b64u(salt16),"n":b64u(nonce24),"c":b64u(ct)}
K    = Argon2id(code, salt, t=3, m=65536 KiB, p=1, 32)
k2   = HKDF(K, salt, "Tropfen/qr2/S2", 32)      k1 = HKDF(K, salt, "Tropfen/qr2/S1", 32)
ct   = XC(k2, nonce, aad = "Tropfen/qr2|" ‖ id ‖ "|" ‖ exp)(S1-Daten(k1, "Tropfen/qr2").encrypt(zlib(canon(keyring)), nonce))
code = 8 characters of ABCDEFGHJKLMNPQRSTUVWXYZ23456789 (always present since 3.9.7: without a code the keyring stood
       readable in the QR). Input: NFKC, upper case, spaces/"-"/"_"/"." removed; any other character than A–Z and 0–9
       is an error (it was silently dropped before, so different codes gave the same key).
```
`#qr1=` names the link part; the format is in `v`. Version 1 (keyring in clear, or with code but without S1) MUST be
refused with a hint to update the sender. The inflated keyring is limited to 256 KiB.
Readers MUST reject expired codes (`now > exp`) and MUST remember accepted `id`s per device and reject them again ("one-time").
The fragment is never sent to a server; the web app removes it from the address bar immediately.

## 9. File hidden in a PNG image (3.9)
A complete `.trpf` file (§5) can be embedded in a lossless PNG (`tropfen/core/stego.py` = `discord/src/stego.js`):
```
payload = "TRSG" ‖ u32_be(n) ‖ trpf(n bytes) ‖ u32_be(CRC-32(trpf))
```
The payload bits (most significant bit of each byte first) replace the least significant bit of R, G and B of the pixels in
row order from the top left; alpha is never changed. Capacity = width·height·3/8 − 12 bytes. The result is always an 8-bit
RGBA PNG. Readers decode the PNG (8 bit, grey/RGB/palette, ± alpha, all filters, no interlace), read the header and verify
length and CRC before handing the bytes to the `.trpf` decoder. The image only hides *that* data exists; secrecy comes from §5.
3.9.1: any picture format may serve as cover (decoded to RGB first); a cover that is too small is enlarged by an integer
factor k (each pixel repeated k×k) so that the payload fits; very large photos are scaled down to about 3 megapixels.
3.9.7: images never exceed 40,000,000 pixels – readers refuse larger ones, so writers must not produce them (payload up to
14,999,988 bytes); `n` bytes need `ceil((n + 12)·8 / 3)` pixels.

## 10. Audio transport (informative)
BFSK and the OFDM modem (profiles P0–P2, LDPC IRA codes derived via SHAKE, QAM, fountain sessions) and the direct link
protocol v2 (X25519 + ML-KEM-768/1024 key exchange with SAS, ARQ; 3.9: file metadata may carry `"fid"` = first 32 hex digits of
SHA-256("Tropfen/fid|" ‖ name ‖ "|" ‖ size ‖ "|" ‖ [mtime seconds] ‖ first 64 KiB ‖ last 64 KiB) – a receiver that kept the
decrypted prefix of an interrupted transfer with the same `fid`, total and metadata length acknowledges up to that point so
the sender skips it; live broadcast replies `ok`/`nachschub` carry a station id `"von"`) are specified by `tropfen/audio/*.py`; the JavaScript port
in `discord/src/funk/` is tested sample-exact against it (`discord/test/ofdm_compat.mjs`, `link_compat.mjs`).

3.9.1 additions:
* **Code rate 1/3** (rate index 4, LDPC (2304, 768) IRA code built like the others). The 2-bit rate field of the 64-bit
  OFDM frame header is full, so rate 1/3 is signalled as header **version 2** with rate field 0; versions ≤ 3.9 ignore such
  frames. Required SNR ≈ 2.2 dB below rate 1/2 of the same modulation.
* **ML-KEM-1024 (3.9.2):** the caller adds `"kem1024": true` to the connect metadata. A responder that supports it
  answers the key exchange with an ML-KEM-1024 encapsulation key (1568 bytes) instead of ML-KEM-768 (1184 bytes); the
  caller detects the parameter set from the key length and returns a 1568-byte ciphertext. Older callers never send the
  flag and keep ML-KEM-768. Everything else (transcript, commitment, SAS, session derivation) is unchanged.
* **Voice messages:** an ordinary file transfer whose file name is `Sprachnachricht-YYYYMMDD-HHMMSS.wav`. The file is a
  standard RIFF/WAVE, format tag 0x0011 (IMA ADPCM), mono, 8000 Hz, block align 256 (505 samples per block: 4-byte header
  = predictor int16 LE + step index + 0, then 4-bit codes low nibble first), with a `fact` chunk holding the sample count;
  at most 60 s. Receivers play it on arrival (`tropfen/audio/voice.py` = `discord/src/voice.js`, bit-exact).

## Tropfen-Laufwerke und -Ordner (3.9.7)

Windows: Laufwerke, Ordner und Container. Linux: Ordner, Container und das Öffnen von Laufwerken, die unter Windows
verschlüsselt wurden. Quelltext: `tropfen/laufwerk/`.

**Träger** (Partition, ganzer Datenträger oder Container-Datei `.tlw`), S Byte:
`[ Datenbereich, ab Sektor 0 ][ Verwaltung 32 MiB ]`. Verwaltung: Kopf A (64 KiB) · virtueller GPT-Anfang (1 MiB,
verschlüsselt) · GPT-Ende (1 MiB, verschlüsselt) · Journal-Kopf (2 × 4 KiB) · Journal-Daten · … · Kopf B (letzte 64 KiB).
Windows bekommt über iSCSI (nur 127.0.0.1, CHAP-Passwort je Einbinden neu) eine virtuelle Platte
`[GPT 1 MiB][Datenbereich][GPT 1 MiB]` mit einer Partition über dem Datenbereich.

Linux (`linux.py`): Tropfen beantwortet selbst das FUSE-Protokoll (7.31) auf `/dev/fuse` und zeigt genau eine Datei
`platte.img` = Datenbereich entschlüsselt (Modus 0600, `default_permissions`). Ein Shell-Skript mit Systemrechten (`pkexec`;
stdin = `/dev/fuse`, stdout = Socket-Paar in beide Richtungen) hängt FUSE unter `/run/tropfen.XXXXXX/p` ein (nur root kann den
Pfad ändern, `allow_other`, nosuid, nodev, noexec), legt ein Loop-Gerät an (`--direct-io`, Sektorgröße wie im Kopf) und hängt
das Dateisystem ein (nosuid, nodev): unter `/media/<Benutzer>/<Name>` bzw. `/run/media/…` oder im Ordner. Beim Ordner: `cd`
dorthin, `pwd -P` und Besitzer prüfen, dann über `.` einhängen (`mount -c`), damit kein Tausch gegen einen Link hilft. Es nimmt
nur feste Wörter an (`geraet`, `laufwerk FS`, `ordner FS`, `aushaengen`, `loesen`, `ende`), sichert alle 10 s (`sync -f`) und räumt
beim Ende der Verbindung auf (`umount -f` kappt FUSE zuerst). Kopieren und Vergleichen auf dem Laufwerk macht ein eigener Prozess
(`arbeit.py`), damit der FUSE-Prozess nie auf sich selbst wartet. TRIM wird nicht durchgereicht. Partitionen vom Typ
„Tropfen“ (GPT-Kennung bzw. MBR 0x7F, `lsblk`): Das Skript liest den Typ selbst vom Datenträger (`blkid -p`), überlässt das Gerät
dem Benutzer (`chown`), und sobald Tropfen es geöffnet hat (`offen`), gehört es wieder dem System. Ohne pkexec: iSCSI-Ziel und
`iscsiadm`-Befehle.

**Kopf** (je Kopie): `MAGIC "TROPFEN-LAUFWERK"` (16) · `<HHI` Format, 0, Länge · SHA-256 der JSON-Bytes (32) · Nullen
bis 64 · kanonisches JSON. Das JSON enthält `v` (Format), `uuid`, `name`, `bs`, `sektoren`, `daten`, `chiffre`, `zustand`
(`fertig`/`verschluesseln`/`entschluesseln`/`klar`), `seq`, `slots`, GPT-GUIDs, Zusatzangaben (`art`, `ordner`,
`ordner_zustand` …) und `mac` = HMAC-SHA-256(HKDF(Hauptschlüssel, "Tropfen-LW/kopf-mac"), JSON ohne mac). Die neuere
gültige Kopie (höchstes `seq`, echte HMAC) gilt.

**Formate**
- Format 4 steht nur WÄHREND einer Umwandlung im Kopf (`zustand` = `verschluesseln` oder `entschluesseln`); `v_fertig` nennt
  das eigentliche Format, das danach wieder dort steht. Ältere Fassungen fassen so ein Laufwerk nicht an. Neu daran sind die
  Belegungskarte und das Journal mit fertigem Geheimtext (unten, „Umwandeln“).
- Format 5 steht im Kopf, solange es unlesbare Stellen gibt, während und nach einer Umwandlung (`v_fertig` wie bei Format 4).
  `stellen` = [[Sektor, Anzahl, Art], …], ganze 4-KiB-Blöcke, höchstens 1000 Einträge. Art 0: dort steht Klartext, 1: Geheimtext
  (jeweils umgekehrt wie ringsum), 3: unbekannt (Lesen meldet immer einen Fehler). `nachtrag` = {wo: [[Sektor, Anzahl], …], mac}:
  Diese Stellen werden gerade neu beschrieben, ihr neuer Inhalt liegt im kleinen Journal (256 KiB ab 3 MiB + 64 KiB der
  Verwaltung). Ohne `stellen` steht wieder Format 3 (bzw. 4) da.
- Format 3 (neu): Hauptschlüssel 3 × 64 Byte. Jeder Sektor: zuerst das echte S1 für Daten (§4.4: Wurzel = Schlüssel 1,
  Kontext `"Tropfen-LW/S1-Daten"`, Abschnitt = u64_be(Sektornummer)), dann XTS-AES-256 mit Schlüssel 2 (S2), dann mit
  Schlüssel 3 (S3), Tweak = Sektornummer (`chiffre = "S1(1a-1d, Daten)>S2 aes-256-xts>S3 aes-256-xts"`). Schlüsselplätze:
  `bund`, `wiederherstellung2`, `auto`, `datei` – kein `passwort`, kein 48-Ziffern-Schlüssel.
- Format 2 (nur am 22.12.2026, wird weiter geöffnet): wie Format 3, aber in zwei Fassungen unter derselben Nummer. Mit
  `chiffre = "S1>S2>S3 aes-256-xts"` ist die erste Schicht ebenfalls XTS-AES-256 (Schlüssel 1), mit der Angabe von oben
  ist es Format 3. Maßgeblich ist immer das mit `mac` geprüfte Feld `chiffre`; passt es nicht zur Nummer oder ist es
  unbekannt, bleibt das Laufwerk zu. Prüfwerte beider Fassungen: `tests/vectors/laufwerk_alt.json`.
- Format 1 (alt, wird weiter geöffnet): Hauptschlüssel 64 Byte, eine XTS-Schicht; Plätze `passwort`, `wiederherstellung`
  (48 Ziffern = 16 Byte), `auto`, `datei`.

**Schlüsselplatz** = `{id, art, name, zeit, salz (32 B), nonce (12 B), ct, kdf?}`; `ct` = AES-256-GCM(KEK, nonce,
Hauptschlüssel, AAD = "Tropfen-LW|" ‖ uuid ‖ "|" ‖ id ‖ "|" ‖ art).
- `bund`: Teile t1 = NFKC(Master S1), t2 = NFKC(Master S2), t3 = s3_secret(Master S3, Zusatzschlüssel). Für jede Stufe i:
  s_i = HKDF(salz, "", "Tropfen-LW/bund/salz/S<i>")[:16]; k_i = Argon2id → scrypt (wie Nachrichten; S1/S2: Argon2id
  t=2, 125 MiB, p=4; S3: t=4, 320 MiB, p=4; scrypt N=2^17, r=8, p=1) mit Bezeichnung "Tropfen-LW/bund/S<i>".
  KEK = HKDF(k1 ‖ k2 ‖ k3, salz, "Tropfen-LW/bund/kek"). Ein KEK aus allen drei: getrennt verpackte Schichten ließen sich
  einzeln raten.
- `wiederherstellung2`: 512 Zeichen aus dem festen Alphabet `WH2_ALPHABET` (639 Zeichen: GEN_ALPHABET, QWERTZ32,
  Buchstaben- und Ziffern-Alphabete von S1, Legacy-Pool S5 – in dieser Reihenfolge, doppelte nur einmal; neue Zeichen nur
  hinten anhängen). Einlesen: NFC (nie NFKC), Leerraum entfernen. KEK = HKDF(SHA-512(UTF-8), salz,
  "Tropfen-LW/wiederherstellung2").
- `auto`/`datei`: KEK = HKDF(Geheimnis ≥ 16 B, salz, "Tropfen-LW/<art>").

**Umwandeln ohne Datenverlust**: NTFS um 32 MiB verkleinern (Platz für die Verwaltung), Partition exklusiv sperren
(`FSCTL_LOCK_VOLUME`; geht es nicht: Meldung „wird benutzt“ mit den Programmen/Explorer-Fenstern; auf Wunsch wie
`chkdsk /X`: `FSCTL_DISMOUNT_VOLUME`, dann erneut sperren – ohne echte Sperre nie weiter), Kopf + Anfang über den
gesperrten Griff schreiben, Partitionstyp `045826eb-5fc4-44b8-b2ca-223fc7fb4a7b` + versteckt, dann im Hintergrund in
16-MiB-Stücken verschlüsseln (Stromausfall: geht an derselben Stelle weiter).
- Ein belegtes Stück: lesen, verschlüsseln, zur Gegenprobe wieder entschlüsseln und vergleichen, Geheimtext ins Journal (ab 4 MiB der Verwaltung), Puffer leeren, Journal-Kopf
  `offen = {start, anzahl, art: "geheim", mac}` (mac = HMAC über SHA-256 des Geheimtexts), Puffer leeren, Geheimtext an seine Stelle,
  Puffer leeren, Journal-Kopf mit neuer Grenze, Puffer leeren. Ein offener Schritt wird beim Entsperren aus dem Journal wiederholt.
  Beim Entschlüsseln (von hinten nach vorn) ebenso; im Journal steht dann der alte Geheimtext.
- Belegungskarte (`karte = {id, gruendlich}` im Kopf, Seiten zu 4 KiB ab 20 MiB der Verwaltung: id 8 B · Nummer u32 · 0 u32 · 4048 B
  Bits · HMAC-SHA-256 über "karte|" ‖ Rest): Bit i = 1 heißt, Stück i ist belegt. Leere Stücke werden bei „gründlich“ mit Zufall
  überschrieben, sonst übersprungen (keine Rettung nötig). Drei Quellen, leer ist nur, was alle leer nennen: Windows
  (`FSCTL_GET_VOLUME_BITMAP`, kurz vor dem Sperren – danach antwortet es nicht mehr), dann unter exklusiver Sperre von der Platte
  `$Bitmap` und alle Läufe aller Einträge der `$MFT`. Anfang und Ende sind immer belegt. Ohne Karte wird alles umgewandelt, wenn
  etwas nicht passt: Protokoll (`$LogFile`) nicht abgeschlossen, Dateisystem als fehlerhaft markiert, ein Eintrag kaputt, Windows
  und Platte weit auseinander, oder es gibt Schattenkopien (deren alte Inhalte liegen in „leeren“ Clustern).
  Regel für jedes Schreiben in ein leeres Stück, das noch nicht dran war: erst Bit setzen, Seite schreiben, Puffer leeren – dann
  die Daten. Eine Seite mit falschem HMAC gilt als ganz belegt.
- „Tropfen entfernen“: ab jetzt jedes Schreiben vermerken, Windows alles wegschreiben lassen, Belegung erfragen, beides
  zusammennehmen; leere Stücke bleiben stehen (Geheimtext, also Zufall). Geht auch mitten im Verschlüsseln: Die Grenze bleibt,
  nur die Richtung dreht sich um (Journal-Eintrag mit `modus = entschluesseln`, dann der Kopf).
- Unlesbare Stellen: Lässt sich ein Stück nicht lesen, liest Tropfen es in Teilen zu 64 KiB und dort, wo es klemmt, zu 4 KiB. Was
  unlesbar bleibt, wird ausgelassen (im Journal `offen.ohne`, danach im Kopf `stellen`); sind es mehr als 768 KiB in einem Stück,
  hält die Umwandlung an. Ganz am Ende folgt für jede Stelle noch ein Versuch. Schreibt Windows auf eine solche Stelle, kommt der
  neue Inhalt erst ins kleine Journal, dann der Vermerk `nachtrag` in den Kopf, dann an die Stelle; danach fällt der Eintrag weg.
- Nimmt die Platte mitten in einem Schritt nichts mehr an, wartet dieses Stück: Zugriffe darauf melden einen Fehler, alles andere
  geht weiter, und der nächste Schritt wiederholt ihn aus dem Journal.
- Stimmt das Journal beim Wiederholen nicht (die Platte hatte es als gesichert gemeldet und bei einem Stromausfall doch verloren),
  geht das Laufwerk trotzdem auf. Tropfen vergleicht jeden Sektor des Stücks mit dem Journal: gleich heißt schon Geheimtext, gleich
  dem entschlüsselten Journal heißt noch Klartext – beides wird zu Ende gebracht. Blöcke, in denen etwas anderes steht, werden
  nicht angefasst und gelten als unbekannt (Art 3), bis sie neu beschrieben sind.
- Kopf schreiben: immer zuerst über die ältere der beiden Kopien, Puffer leeren, dann über die andere. Sind sie beim Entsperren
  verschieden, schreibt Tropfen gleich beide neu. Ein unlesbarer oder falscher Journal-Platz zählt nicht, dann gilt der andere.

**Tempo**: S1 → S2 → S3 je Sektor gibt es zweimal, in Python (`xts.Kaskade`, das Vorbild) und in C (`laufwerk/kern/lwkern.c`, nur
64-Bit-Windows/-Linux; vier SHAKE-256 gleichzeitig mit AVX2, AES-NI). Bei jedem Start rechnen beide dieselben Zufallsdaten; bei einer
Abweichung oder ohne die Bibliothek rechnet Python. Große Anfragen laufen auf mehreren Fäden.

**Ordner wie BitLocker** (Windows; Linux ebenso mit ext4, einem Einhängepunkt im Ordner, Modus 0500 statt ACE und Links, Rechten
und Zeiten erhalten): neben dem Ordner `Name.tropfen.tlw` (unter Windows versteckt, Format 3, Kopf `art = "ordner"`,
`ordner = Pfad` beim Anlegen). Der Ordner zu einem Container ist immer der daneben ohne die Endung `.tropfen.tlw`, nicht der
gespeicherte Pfad – Umziehen und andere Laufwerksbuchstaben schaden nicht; heißt die Datei anders, ist sie ein normales Laufwerk.
Entsperrt: Volume der Tropfen-Platte als NTFS-Bereitstellungspunkt IM Ordner (`Add-PartitionAccessPath`, kein Buchstabe).
Gesperrt: Bereitstellung aufgehoben, im Ordner nur `GESPERRT - mit Tropfen entsperren.txt` und `desktop.ini` (beide mit Marke
`[Tropfen-Ordner]` – nur eigene Dateien werden je gelöscht), Ordner-ACE „Jeder: verweigern WD, AD, DC“. Umwandeln: Bestand (Größe,
mtime) → kopieren (robocopy) → Platte ab- und wieder anmelden, damit wirklich aus dem Container gelesen wird → JEDE Datei
SHA-256-Vergleich → `ordner_zustand = kopiert` → nur unveränderte Originale löschen → `fertig` → im Ordner bereitstellen.
Ordnerschutz entfernen: zurückkopieren, vergleichen, Datenträger leeren (`FlushFileBuffers` auf das Volume bzw. `syncfs`), erst
dann den Container löschen. Abgelehnt: kein NTFS, Netzlaufwerke, Links/Junctions im Ordner, „nur online“-Dateien,
Cloud-Sync-Ordner, Windows-/Programm-/Tropfen-Ordner.
