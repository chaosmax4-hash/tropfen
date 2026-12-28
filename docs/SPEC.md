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

### 2.5 Keyring mark ("Merkzeichen", 3.9.7 from 28 Dec 2026)
A reader with many keyrings would have to run the slow derivation once per keyring. New keyrings therefore carry a random 16-byte *mark key*
(§6, `merkzeichen`), and writers that know it replace the last 4 bytes of one random value that is public anyway:
```
mark(art, b, salt) = HMAC-SHA-512(mark key, "Tropfen/Merkzeichen|" ‖ art ‖ "|" ‖ b[0:len(b)−4] ‖ salt)[0:4]          b ends with this mark
  S2 as the highest stage      b = r (22 bytes, §4.2)      art = "S2"       salt = empty
  S3 messages                  b = nonce24 (§4.3)          art = "S3"       salt = salt32
  files for one keyring        b = n3 (§5)                 art = "Datei"    salt = salt3
```
Readers compute this for all their keyrings (microseconds) and try the one that fits first. It is only a hint: without a match – keyring typed in by
hand, damage on the way, a file for several keyrings, anything older – they try all keyrings one after the other as before. The format does not change,
and a reader that knows nothing of it needs no change. To everyone else the 4 bytes are random like the rest: nobody can see whether there is a mark,
whose it is, or whether two messages belong together. The mark key is drawn at random and is not derived from the masters, so it is of no use for
guessing them. 20 (18) random bytes remain in the nonce. Reference: `tropfen/core/merkzeichen.py` = `merkNonce`, `merkKopf` in `discord/src/core.js`.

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

A signed message (§4.6) differs only inside: `payload = 0x05 ‖ binding ‖ pad_len ‖ random(pad_len) ‖ signature(102, already sent through
S1) ‖ UTF-8(S1 text)`, with the same rule for `pad_len`. From outside it cannot be told apart from an unsigned one. The low bits of the first
byte say what follows the padding: bit 0 = signature (102 bytes), bit 1 = details (8 bytes, §4.7), always in this order; so 0x06 has details
only and 0x07 both. Bit 2 is always set.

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

**Extra layers (optional, 3.9.7):** with the setting "Zusatz-Schichten" on, `c3` additionally goes through the ciphers of set 1 or set 2
(§4.5) and the tag uses another context; nothing else changes. Length and look stay the same. Readers compute all three tags (the slow
derivation runs once) and learn from the one that matches which set is on, if any.
```
Z    = "Kalyna-256/512 > Kuznyechik > SM4 > ARIA-256"                                                      (set 1)
     = the same ‖ " > Camellia-256 > SEED > LEA-256 > Serpent-256 > Twofish-256"                           (set 2)
S3_CONTEXT_Z = "Tropfen3.9.7/S3+Zusatz|" ‖ Z ‖ "|CTR|HMAC-SHA512-256"
c4   = extra(material(HKDF(k("zusatz", 64), nonce, "Tropfen/extra|Nachricht", 64)), 0)(c3)          k(…) as in §2.3
tag  = HMAC-SHA-512(k_mac, S3_CONTEXT_Z ‖ salt ‖ nonce ‖ c4)[0:32]          raw3 = salt ‖ salt ‖ salt ‖ nonce ‖ tag ‖ c4
```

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

### 4.5 Extra layers (`Zusatz-Schichten`, 3.9.7)
Block ciphers from many countries, each with its own key, on top of S1 → S2 → S3 – never instead of them, off by default. Set 1 is the first
four, set 2 all nine. Drives use the first four in another mode (§11). If one of the methods had a backdoor, the others would still protect.
They do not help against a backdoor in the random number generator, in the key derivation or in the program itself.

| Order | Cipher | Standard | Key | Block |
|---|---|---|---|---|
| 1 | Kalyna-256/512 (Ukraine) | DSTU 7624:2014 | 64 | 32 |
| 2 | Kuznyechik (Russia) | GOST R 34.12-2015, RFC 7801 | 32 | 16 |
| 3 | SM4 (China) | GB/T 32907-2016 | 16 | 16 |
| 4 | ARIA-256 (South Korea) | KS X 1213, RFC 5794 | 32 | 16 |
| 5 | Camellia-256 (Japan) | RFC 3713 | 32 | 16 |
| 6 | SEED (South Korea) | RFC 4269 | 16 | 16 |
| 7 | LEA-256 (South Korea) | KS X 3246, ISO/IEC 29192-2 | 32 | 16 |
| 8 | Serpent-256 (Europe) | AES finalist | 32 | 16 |
| 9 | Twofish-256 (USA) | AES finalist | 32 | 16 |

```
material(h)    = for each cipher in order: HKDF(h, "", "Tropfen/extra/" ‖ name, key + block − 8)        name = "Kalyna" | "Kuznyechik" | "SM4" | "ARIA"
                 = its key ‖ the first block − 8 bytes of its counter block                               | "Camellia" | "SEED" | "LEA" | "Serpent" | "Twofish"
                                                                                                          (192 bytes for set 1, 376 for set 2)
extra(m, z)(x) = for each cipher in order: x = x XOR stream       stream = E(key, start ‖ u64_be((z + i) mod 2^64)) for block i = 0, 1, …
```
The same operation removes the layers again. No value of `(h, z + i)` may ever be used twice. Reference: `tropfen/core/zusatz.py` and
`zusatz2.py`, `tropfen/laufwerk/kern/zusatz.h` and `zusatz2.h` (also inside the WebAssembly core); vectors: `tests/vectors/zusatz.json` and
`zusatz2.json`; the official test values of the standards are in `tests/test_zusatz397.py` and `tests/test_zusatz2_397.py`.

### 4.6 Signatures (3.9.7)
Whoever has the keyring can read *and* write. A signature shows which of these people wrote something. It is optional, made with Ed25519
(RFC 8032) from a 32-byte secret that belongs to one person, and always sits inside the encryption: from outside nobody sees whether or by
whom something was signed.
```
CTX       = "Tropfen-Unterschrift/1/"
binding   = HKDF(root2, "", CTX ‖ "Bindung|2", 32)                        messages with S1 + S2
            HKDF(root2 ‖ S3 secret (§2.3), "", CTX ‖ "Bindung|3", 32)      messages with S1 + S2 + S3, and files
            HKDF(G, hh, "Tropfen3.4/Datei/Mehrere|Unterschrift", 32)       files for several keyrings (§5, version 6): bound to the whole header
signature = time(6, big-endian, ms since 1970) ‖ public key(32) ‖ Ed25519(secret, CTX ‖ kind ‖ 0x00 ‖ binding ‖ time ‖ content)(64)      (102 bytes)
  message:  kind = "Nachricht"   content = h ‖ details (§4.7, the 8 bytes before S1; nothing if there are none)       h = SHA-512(UTF-8(S1 text))
            in the envelope (§4.2) it is sent through S1 first: S1-Daten(HKDF(root1, h, CTX ‖ "S1", 32), CTX ‖ "S1").encrypt(signature, h[0:16])
  file:     kind = "Datei"       content = SHA-512(block 0 as it is stored, with its padding) ‖ SHA-512(the file)
ID        = upper(hex(SHA-512(CTX ‖ "Kennung|" ‖ public key)[0:12])) in groups of 4                       (24 characters, for comparing by phone)
```
The binding makes a signature worthless in any other keyring: otherwise a recipient could encrypt a signed message again and send it to
someone else as if it had been written for them. Verifiers MUST refuse public keys and `R` values of small order (libsodium does) and MUST
show a wrong signature as wrong, not as missing. Messages with S1 alone are not signed. Honest limits: the time is what the sender claims,
and Ed25519 does not withstand a large quantum computer (forging would still need the keyring as well; the encryption is not affected).
Reference: `tropfen/core/signatur.py` = `discord/src/signatur.js`; vectors: `tests/vectors/signatur.json`.

### 4.7 Details of a message: expiry and "only once" (3.9.7)
```
CTX     = "Tropfen-Angaben/1/"
details = u16_be(bit 0 = only once) ‖ u48_be(expiry in ms since 1970, 0 = none)                                                          (8 bytes)
          in the envelope (§4.2) sent through S1: S1-Daten(HKDF(root1, h, CTX ‖ "S1", 32), CTX ‖ "S1").encrypt(details, h[0:16])        h as in §4.6
```
Only with S1 + S2 or S1 + S2 + S3. Readers MUST refuse a message whose other bits are set (a newer Tropfen is needed), MUST NOT show the text once the
expiry has passed, and MUST show an "only once" text a single time per device. For that they remember only
`hex(SHA-256(CTX ‖ "Kennung|" ‖ nonce))[0:32]` (nonce of S2; for files `n2`) and when it was opened (`einmal.json`), never any content; if this list
cannot be read or written, the message stays closed. Files carry the same in their metadata (§5). Honest limits: whoever has seen the content can keep
it, and somebody with the keyring and a program of their own is not bound by it. Reference: `tropfen/core/angaben.py`, `tropfen/data/einmal.py` =
`discord/src/angaben.js`, `einmal.js`; vectors: `tests/vectors/angaben.json`.

## 5. File container `.trpf`
Every file goes through all three layers, always in this order: S1 → S2 → S3. Writers MUST write version 3 with stage 3; there is no
choice for files (since 23 Dec 2026), and a missing master key is an error, never a reason to use fewer layers. Version 3 (Tropfen
3.9.7 from 22 Dec 2026) uses the real S1 for data (§4.4). Stage 2 (S1 + S2 only), version 2 (S1 only as a keystream) and version 1
(3.4–3.9.6, no S1 layer) MUST still be read and MUST NOT be written.
Files encrypted in one go (each file of a folder) MAY share `salt3`: the slow derivation then runs once, and every file still has its
own keys, because the sub-keys also depend on its random `n3`.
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

**Checksum of the original (3.9.7 from 28 Dec 2026):** `"sha256"` in the metadata is the SHA-256 (64 hex digits) of the original. Writers add it when they can
read the file twice in reasonable time (up to 2 GB, not for folders); above that they only show it at the end. Readers that find it MUST compare it
after the last block and refuse the file if it differs.

**Continuing (desktop and Android app, informative):** while a big file is being encrypted, the result is called `target.trpf.unfertig`. If it breaks off after
256 MB or more, it stays. Next time the app continues with the same random values, but only if the original is provably unchanged: up to 2 GB by its
`sha256`, above that by the list `target.trpf.unfertig.liste` (for every 256 blocks, written before they are encrypted: SHA-256 of the original so far,
encrypted with a key from S3). Everything that is already there is checked block by block, and the last good block is encrypted once more and must come
out identical. Files with a signature block at the end, parts, folders and files for several keyrings always start again (`tropfen/core/fortsetzen.py`).

Further optional metadata (3.9.7): `"bis"` (expiry, ms since 1970), `"einmal": 1` (only once, both as in §4.7), `"notiz"` (a note for the recipient,
at most 2000 characters), `"fuellung": 1` (hidden size, below).

**Extra layers (version 5):** exactly like version 3, but `head[4] = 0x05`, `head[7] = 0x01` or `0x02` (the set of ciphers, §4.5), and the ciphertext of
every block additionally goes through §4.5:
`c = extra(material(HKDF(k("zusatz", 64), n3, "Tropfen3.4/Datei/S3|zusatz", 64)), i · 2^24)(AESCTR(…)(e))`, `k(…)` = §2.3 with `salt3`. A
reader that does not know the number in `head[7]` MUST say that a newer Tropfen is needed.

**Several keyrings and hidden size (version 6, 3.9.7 from 27 Dec 2026):** like version 3 (or 5: `head[7]` = 0, 1 or 2 names the extra layers), with
`head[4] = 0x06`. Flag bit 1 = for several keyrings. The file then gets a random secret `G` of 64 bytes, and behind the header stand the envelopes:
```
basis     = head as in version 3, with stage 3                    hb = SHA-512("Tropfen3.4/Datei/head|" ‖ basis)[0:32]
head      = basis ‖ N ‖ envelope[0] … envelope[N−1]               N (1 byte) = smallest of 4, 8, 16, 32, 64, 128 that is enough;   128 bytes each
envelope  = for the keyring in place p: seal(p, bind ‖ S1-Daten(k1, …).encrypt(G, u64_be(p)))      all keys, nonces and layers as version 3/5 with THIS
            keyring, block number p, aad = hb ‖ u64_be(p) ‖ 0x00; seal = S2, then S3 (then the extra layers). Places are drawn at random, free ones are random bytes.
keys      = sub(l, s, n) = HKDF(G, s, "Tropfen3.4/Datei/Mehrere|" ‖ l, n):   k1 = sub("S1", n1, 32), k2 = sub("S2", n2, 32), bind = sub("Bindung", n2, 32),
            k_aead, k_shake, k_aes = sub("S3|aead" | "S3|shake" | "S3|aes", n3, 32), k_mac = sub("S3|mac", n3, 64), extra layers: material(sub("S3|zusatz", n3, 64))
```
The blocks follow as always; `hh` and the HMAC cover the whole head including the envelopes. Nobody sees for whom a file is, and only roughly for how many.
A reader derives its own keys once and tries every envelope with them. A signature is bound to the whole head, so that no recipient can pass a signed file
on as if it had been written for somebody else.
Hidden size (`"fuellung": 1` in the metadata): after the data and before the signature come blocks of zero bytes until the whole file has the next step of
the Padmé scheme: for `n > 4096` with `e = ⌊log2 n⌋`, `m = 2^(e − bits(e)) − 1`: `(n + m) & ~m`, otherwise 4096. That is at most 6 % more. Readers drop these
blocks and MUST check that they are zero.

**Signature:** the metadata then contain `"unterschrift": 1`, and after the data there is one more block, never compressed and encrypted like
the others: `"TRPS" ‖ 0x01 ‖ signature` (§4.6). It carries the `last` bit, so it cannot be cut off without notice; if it is missing or
unreadable, the file counts as damaged. When a file is moved to another keyring ("Dateien umschlüsseln"), the owner's own signature is made
again; someone else's cannot be kept and is dropped (the program says so).

**Checking and rescuing (3.9.7):** because every block has its own tag and number, a reader can tell exactly which blocks are damaged
(`tropfen/core/filecheck.py` = `discord/src/filecheck.js`, same findings on the same bytes). Rescuing writes the intact blocks at their
old place into a new file and fills the gaps with zeros. Nothing after a block with the `last` bit belongs to the file.

**Error protection (version 4, 3.9.7 from 23 Dec 2026):** an optional outer shell around a finished version 3 file. It adds data from which
broken places can be *restored*; it knows no key, and the encryption inside is unchanged. The file is a sequence of sections. Each carries
`L ≤ 64·30·4092` bytes of the inner file; all sections except the last are full.
```
section = hdr ‖ shards ‖ hdr
hdr     = "TRPF" ‖ 0x04 ‖ rate(1…5) ‖ (0x01 if last section else 0x00) ‖ 0x00 ‖ u64_be(section number) ‖ u32_be(L) ‖ 8 zero bytes
          ‖ u32_be(CRC-32 of the 28 bytes before)
D       = max(1, ⌈L / (30·4092)⌉)       n = ⌈L / (30·D)⌉
rows    = the L bytes, zero-padded to 30·D·n, are rows 0…29 of D·n bytes; rows 30…29+m are parity
          m = 6 (rate 1, "5/6"), 10 (2, "3/4"), 15 (3, "2/3"), 30 (4, "1/2"), 60 (5, "1/3")
parity  = row[30+j][x] = Σ_{i<30} C[j][i] · row[i][x]  in GF(2^8), polynomial 0x11D, C[j][i] = 1 / ((30 + j) XOR i)      (Cauchy matrix)
shards  = for r = 0…29+m, for s = 0…D−1:  t = row[r][s·n : (s+1)·n];  t ‖ u32_be(CRC-32(u64_be(section number) ‖ u32_be(r·D + s) ‖ t))
```
Any 30 of the 30 + m shards of a column `s` give the whole column back. The CRC only finds broken shards (and shards from another place);
it is no protection against an attacker – that is the job of the tags inside. A reader finds the rate in the first header, the last one, or
the headers of the second section; if both headers of the last section are broken, `D` and `n` follow from the file size. Missing bytes at
the end count as broken shards. Columns that cannot be restored are passed on as zeros, so that "rescue" still works. Writers of the reference
implementation use rate 1 for files and folders, and no shell inside images (§9), sound (§10) and chat attachments. Reference:
`tropfen/core/fehlerschutz.py` = `discord/src/fehlerschutz.js`; vectors: `tests/vectors/fehlerschutz.json`.

**Folders (3.9):** the payload is a POSIX/PAX tar stream (UTF-8 names) of the folder; metadata `name` ends in `.tar` and
`ordner` is `true`. Readers that do not support folders simply produce the `.tar` file. Both implementations unpack it
(`tropfen/core/folder.py`; `discord/src/ordner.js` as a ZIP or into a chosen folder) with the same rules: the first path component
is the folder itself, absolute paths and `..` are rejected, links are skipped, a name that is already taken gets ` (2)`.

**Parts (3.9.7):** a finished `.trpf` file (with or without error protection) can be cut into parts of a fixed size, for Discord, e-mail or
FAT32. This changes nothing about the encryption, and joining needs no key. Names look like `film.mkv.teil01von04.trpf` (`part01of04`), but
only the header counts:
```
part = head ‖ piece ‖ SHA-256(piece ‖ head)[0:16]
head = "TRPT" ‖ 0x01 ‖ 0x00 0x00 0x00 ‖ id(8, random, the same in all parts) ‖ u32_be(number, from 1) ‖ u32_be(count ≤ 9999)
       ‖ u64_be(length of the whole file) ‖ u64_be(position of this piece) ‖ u64_be(length of this piece)                    (48 bytes)
```
The checksum says *which* part is damaged; against deliberate changes the tags of the `.trpf` protect as always. A file that fits into one
part is written as an ordinary `.trpf`. If parts are missing but the error protection is strong enough, readers MAY restore them from it.
Reference: `tropfen/core/teile.py` = `discord/src/teile.js`; vectors: `tests/vectors/teile.json`.

## 6. Keyring (`.json`)
```json
{"format":"Tropfen-Schluesselbund","version":4,"erstellt":"ISO-8601","s1_master":"…","s2_master":"…","s3_master":"…",
 "s3_zusatzschluessel":"…","kalender":null|{"aktiv":bool,"datum":"TT.MM.JJJJ"},"audio":null|{…},
 "fingerabdruck":"XXXX-XXXX-XXXX-XXXX","name":"optional","merkzeichen":"32 hex, optional","pruefsumme":"16 hex"}
```
`merkzeichen` is the mark key of §2.5: 16 random bytes, drawn once when the keyring is made and passed on with it. Anything that is not 32 lower-case hex
digits counts as absent.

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

**Splitting a keyring (3.9.7):** "k of n" after Shamir, `2 ≤ k ≤ n ≤ 30`. With fewer than `k` parts nothing about the keyring can be
learned, not even with unlimited computing power.
```
core    = zlib(keyring JSON)          s = SHA-256(core)[0:16] ‖ u16_be(len(core)) ‖ core ‖ zero bytes up to a multiple of 64
f       = for every byte of s its own polynomial s + a1·x + … + a(k−1)·x^(k−1) over GF(2^8), polynomial 0x11B, a… random
part nr = "TRPA" ‖ 0x01 ‖ k ‖ n ‖ nr ‖ id(8, random, the same in all parts) ‖ u16_be(len(s)) ‖ f(nr) ‖ SHA-256(everything before)[0:8]      as Q32 (§3)
```
Readers find a part anywhere in a text (the first eight characters are always the same), refuse parts with a wrong checksum or a different
`id`, `k` or `n`, and check the hash in `s` after joining. Reference: `tropfen/core/aufteilen.py` = `discord/src/aufteilen.js`; vectors:
`aufteilen` in `tests/vectors/signatur.json`.

## 7. Device sync vault (`tropfen-sync.trps`, 3.9)
```
head = {"format":"tropfen-sync","v":2,"kdf":"argon2id","t":3,"m":262144,"p":1,"salt":B64(16 bytes)}   (m = 65536 before 3.9.7)
K    = Argon2id(NFKC(password) UTF-8, salt, t, m KiB, p, 32)
k2   = HKDF(K, salt, "Tropfen/sync2/S2", 32)      k1 = HKDF(K, salt, "Tropfen/sync2/S1", 32)
ct   = XC(k2, nonce24, aad = canon(head))(S1-Daten(k1, "Tropfen/sync2").encrypt(zlib(canon(state)), nonce24))   (§4.4)
       version 1 (read only): ct = XC(K, nonce24, aad = canon(head))(zlib(canon(state)))
file = canon(head ∪ {"nonce":B64(nonce24),"ct":B64(ct)}) ‖ "\n"
state = {"items": {ID: {"k":"bund","name":…,"bund":{keyring JSON without pruefsumme},"t":ms,"dev":"16 hex","del":false}
                  | {"k":"bund","name":…,"t":ms,"dev":…,"del":true}
                  | {"k":"unterschrift","name":…,"wert":V,"t":ms,"dev":…,"del":false}      (3.9.7, §4.6; deleted: without "wert", "del":true)}}
ID   = "bund:" ‖ hex(SHA-256(UTF-8(lower(clean_name(name)))))[0:16]
       "unterschrift:ich"                                              V = {"geheim":B64(32 bytes),"seit":ms}       the owner's own secret
       "unterschrift:" ‖ hex(SHA-256(hex(public key)))[0:16]            V = {"pk":hex(public key),"verglichen":bool} someone else's signature
```
Entries of an unknown kind are left out. Each device keeps the last five versions of the vault it has seen ("Ältere Fassungen"), as they were:
encrypted.
`canon` = JSON with sorted keys, no whitespace, non-ASCII unescaped. Merge: for each ID keep the entry with the larger
`(t, dev)`; deletions travel as tombstones. `t` is an integer from 0 to 253402300799999 (year 9999), other entries are
ignored. A device's own change or deletion gets `t = max(clock, t of the version it last merged + 1)` (hybrid clock, 3.9.7):
a device whose clock is far ahead no longer wins against changes made after its version was seen, and one whose clock is
behind does not lose its own changes. A local keyring file that exists but cannot be read is left out of the state – never
written as a tombstone – and is kept as `….beschaedigt-DATE-…` when the merged state restores it. Readers MUST check the header BEFORE running the KDF (3.9.7, E3):
`1 ≤ t ≤ 6`, `8192 ≤ m ≤ 524288`, `1 ≤ p ≤ 4`, `t·m ≤ 786432` – anything else is refused without computing. A NEW vault
is only created with a password of at least 50 bits (estimated like the strength meter; e.g. 5 random words).
Storage: a cloud-synced folder (plus conflict copies `tropfen-sync*.trps`), a secret GitHub gist (file `tropfen-sync.trps`),
a file in a private repository, or an HTTP server (`GET`/`PUT` with `ETag`/`If-Match`; `tropfen/data/syncserver.py`, started with one click in the app
or with `tropfen sync-server`; without a token it only listens on 127.0.0.1). For use from the internet the app puts Caddy in front of it
(`tropfen/data/caddy.py`: fixed version and SHA-256, downloaded once), which gets a certificate for the user's own address; the server itself then listens
on 127.0.0.1 only. If the same keyring was changed on two devices since the last sync, the newer change counts, the other version goes to the bin, and the
program says so.

**Pairing a device (3.9.7):** a one-time QR (§8) whose content is not a keyring but
`{"format":"tropfen-koppeln","v":1,"ziele":{"art":"gist"|"repo"|"server"|"ordner", …},"pw":sync password,"auto":bool}`
(`tropfen/data/koppeln.py` = `discord/src/koppeln.js`). `ziele` holds only the fields of its kind: `gist` token, gist_id · `repo` token,
repo · `server` url, token · `ordner` nothing (the path differs on every device, the new device asks for it). It carries the sync password and
the access token, so QR and code must never travel together.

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
  {"art":"fido:" ‖ hex(SHA-256(credential id))[0:12],"kdf":"hkdf","kennung":B64(credential id),"name":…,"zeit":"YYYY-MM-DD hh:mm","salt":B64(16),"nonce":…,"ct":…}
       at most 8. secret = the 32 bytes that a FIDO2 security key, Windows Hello or a passkey computes with "hmac-secret"/"prf" from
       SHA-256("Tropfen/Tresor/Sicherheitsschluessel|" ‖ id); relying party "chaosmax4-hash.github.io"; user verification (PIN, finger, face) required
       kek = HKDF-SHA-512(secret, salt, "Tropfen/Tresor/fido", 32); ct as above with A = the value of "art"
  {"art":"finger","dienst":"finger","daten":…}      AES-256-GCM key in the Android Keystore that only works right after a strong fingerprint or face check
secret file (.trpk) = "TRPK" ‖ 01 ‖ nonce(24) ‖ XC(HKDF(K, id, "Tropfen/Tresor/S2", 32), nonce, aad = "Tropfen/Tresor/Datei|" ‖ kind)(
                      S1-Daten(HKDF(K, id, "Tropfen/Tresor/S1", 32), "Tropfen/Tresor").encrypt(content, nonce))     kind = "bund" | "auto" | "sync" | "unterschrift"
file name of a keyring = "p_" ‖ hex(HMAC-SHA-256(HKDF(K, id, "Tropfen/Tresor/Namen", 32), casefold(name)))[0:24] ‖ ".trpk"
plugin/web entries     = {"trpk": B64(secret file)} for "keyrings" (kind "bund") and "sync" (kind "sync"); entry "tresor" = tresor.json
```
Readers check the KDF values BEFORE computing (`1 ≤ t ≤ 6`, `8192 ≤ m ≤ 524288`, `1 ≤ p ≤ 4`). New passwords need at least
50 bits; one lock of kind "konto", "passwort", "fido:…" or "finger" must remain, and a security key or finger never without a password, account or
recovery key next to it (a lost one would otherwise lock everything for good). The recovery key uses the 639-character alphabet of the drives. In the Discord
plugin a page may only use its own name: there the relying party is "discord.com" and the key is not discoverable, so such a lock opens the plugin's vault only.
Switching on writes the locks first, then every secret: encrypted, read back, compared, and only then the readable version is
deleted; switching off works the same way backwards and removes `tresor.json` last, so an interruption at any point is
finished by the next opening. While locked, nothing is written (never readable data over encrypted data), the device sync does
not run (a locked keyring is not a deleted one), and nothing falls back to the public default keys. K stays in memory only;
the browser extension keeps it in `chrome.storage.session` until the browser closes.

**Waiting after wrong attempts (3.9.7 from 28 Dec 2026):** three are free, then the next one is possible after 5 s, doubling each time up to 900 s; a right one
or a day without an attempt starts from zero. `versuche.json` (entry `versuche` in browsers) = `{name: [number, time of the last one in s]}`, `name` = `tresor` or
`"laufwerk:" ‖ hex(SHA-256("Tropfen/Versuche|" ‖ uuid))[0:16]`. This slows down someone who sits at the device; it does not protect copied files.

**Log (optional, off by default):** `protokoll.trpk` (entry `protokoll`) is a secret file of kind "protokoll" with a JSON list of at most 1000 entries: what
(`auf`, `zu`, `falsch`, `sync`, `bund_neu`, `bund_weg`, `update`, `leer`, and with a second switch `ver`, `ent` for files), when, and details. Never keys, passwords or
texts. It exists only while the keyrings are protected; switching the protection off deletes it.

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

Packages are never built on GitHub; it only stores the finished files. They are signed on the author's PC. Before signing, the tool reads nothing from the
network: it recomputes the SHA-256 of every local package, compares it with `SHA256SUMS.txt`, requires a `Stand` line for each that is not
newer than the source, and takes the commit from the local `src.zip` (written by `git archive`).
Test cases: `tests/vectors/unterschrift397.json`.

macOS (3.9.7): the app replaces itself with `Tropfen-<version>-macos-{arm64,x64}.zip`. Links and executable bits are kept; a link that
leads outside the package, directly or by way of another link, makes the updater refuse the whole package.

## 8. One-time QR (keyring transfer, 3.9)
A static QR code (byte mode, error correction M; `tropfen/data/qr.py` = `discord/src/qr.js`, identical matrices) whose text is
```
https://chaosmax4-hash.github.io/tropfen/#qr1=<base64url(zlib(canon(body)))>          (no padding)
body = {"v":2,"id":hex(12 random bytes),"exp":unix seconds,"s":b64u(salt16),"n":b64u(nonce24),"c":b64u(ct)}
K    = Argon2id(code, salt, t=3, m=65536 KiB, p=1, 32)
k2   = HKDF(K, salt, "Tropfen/qr2/S2", 32)      k1 = HKDF(K, salt, "Tropfen/qr2/S1", 32)
ct   = XC(k2, nonce, aad = "Tropfen/qr2|" ‖ id ‖ "|" ‖ exp)(S1-Daten(k1, "Tropfen/qr2").encrypt(zlib(canon(keyring)), nonce))
code = 12 characters of ABCDEFGHJKLMNPQRSTUVWXYZ23456789 = 60 bits, shown as XXXX-XXXX-XXXX (always present since 3.9.7: without a
       code the keyring stood readable in the QR; 8 characters until 23 Dec 2026). Input: NFKC, upper case, spaces/"-"/"_"/"." removed; any other character than A–Z and 0–9
       is an error (it was silently dropped before, so different codes gave the same key).
```
`#qr1=` names the link part; the format is in `v`. Version 1 (keyring in clear, or with code but without S1) MUST be
refused with a hint to update the sender. The inflated keyring is limited to 256 KiB.
Readers MUST reject expired codes (`now > exp`) and MUST remember accepted `id`s per device and reject them again ("one-time").
The fragment is never sent to a server; the web app removes it from the address bar immediately.

## 8b. Emergency cards (3.9.7)
A recovery key or a part of a split keyring on paper: a page without scripts, the content as one or two QR codes and once more in characters.
```
lines   = the 512 characters in lines of 64, or the part in lines of 64
code i  = "Tropfen " ‖ i ‖ "/" ‖ n ‖ " " ‖ hex(CRC-32(UTF-8(all lines joined with "\n"))) ‖ "\n" ‖ whole lines, at most 750 bytes      (byte mode, i = 1 … n)
```
The number at the end of the first line says which codes belong to the same card. Readers put them in order and report missing ones; a code without this line
counts as plain text. Tropfen reads the codes from a photo or scan itself (`tropfen/data/qrlesen.py` = `discord/src/qrlesen.js`), without a network.
Reference: `tropfen/app/notfallkarte.py` = `discord/src/notfallkarte.js`.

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

## 11. Tropfen drives and folders (3.9.7)

Windows: drives, folders and containers. Linux: folders, containers and opening drives that were encrypted under Windows. Everywhere else – and here too,
without administrator rights – containers (`.tlw`) can be created, viewed and changed inside Tropfen without mounting: exFAT and FAT32 for reading and
writing, NTFS and ext4 for reading (`tropfen/laufwerk/inhalt.py` = `discord/src/lwdatei.js` and `inhalt.js`; same bytes, same keys, same header). Source:
`tropfen/laufwerk/`. New drives are always written with S1 → S2 → S3 (format 3), on request with four extra layers on top (format 6); there is no other
way to create one.

**Carrier** (partition, whole disk or container file `.tlw`), S bytes: `[ data area, from sector 0 ][ administration 32 MiB ]`.
Administration: header A (64 KiB) · start of the virtual GPT (1 MiB, encrypted) · end of the GPT (1 MiB, encrypted) · journal header
(2 × 4 KiB) · journal data · … · header B (last 64 KiB). Windows gets a virtual disk `[GPT 1 MiB][data area][GPT 1 MiB]` over iSCSI
(127.0.0.1 only, new CHAP password for every mount) with one partition over the data area.

Linux (`linux.py`): Tropfen itself speaks the FUSE protocol (7.31) on `/dev/fuse` and shows exactly one file `platte.img` = the decrypted
data area (mode 0600, `default_permissions`). A shell script with system rights (`pkexec`; stdin = `/dev/fuse`, stdout = socket pair in both
directions) mounts FUSE under `/run/tropfen.XXXXXX/p` (only root can change the path; `allow_other`, nosuid, nodev, noexec), creates a loop
device (`--direct-io`, sector size as in the header) and mounts the file system (nosuid, nodev): under `/media/<user>/<name>` or
`/run/media/…`, or inside the folder. For a folder it does `cd`, checks `pwd -P` and the owner and then mounts over `.` (`mount -c`), so that
swapping the folder for a link does not help. It only accepts fixed words (`geraet`, `laufwerk FS`, `ordner FS`, `aushaengen`, `loesen`,
`ende`), flushes every 10 s (`sync -f`) and cleans up when the connection ends (`umount -f` cuts FUSE first). Copying and comparing on the
drive is done by a separate process (`arbeit.py`), so the FUSE process never waits for itself. TRIM is not passed on. Partitions of type
“Tropfen” (GPT type or MBR 0x7F, `lsblk`): the script reads the type from the disk itself (`blkid -p`), hands the device to the user (`chown`),
and as soon as Tropfen has opened it (`offen`) it belongs to the system again. Without pkexec: iSCSI target and `iscsiadm` commands.

**Header** (each copy): `MAGIC "TROPFEN-LAUFWERK"` (16) · `<HHI` format, 0, length · SHA-256 of the JSON bytes (32) · zeros up to 64 ·
canonical JSON. The JSON holds `v` (format), `uuid`, `name`, `bs`, `sektoren` (sectors), `daten` (data sectors), `chiffre` (cipher), `zustand`
(state: `fertig` done / `verschluesseln` encrypting / `entschluesseln` decrypting / `klar` plain), `seq`, `slots`, GPT GUIDs, extra fields
(`art`, `ordner`, `ordner_zustand` …) and `mac` = HMAC-SHA-256(HKDF(master key, "Tropfen-LW/kopf-mac"), JSON without mac). The newest valid
copy counts (highest `seq`, genuine HMAC).

**Formats**
- Format 4 stands in the header only DURING a conversion (`zustand` = `verschluesseln` or `entschluesseln`); `v_fertig` names the real format,
  which returns afterwards. Older versions do not touch such a drive. New in it: the allocation map and the journal with finished ciphertext
  (see “Converting” below).
- Format 6 (3.9.7 from 27 Dec 2026, optional): format 3 and above it Kalyna-128/256 → Kuznyechik → SM4 → ARIA-256, each as XTS (IEEE 1619) with its own
  keys and the sector number as tweak (`chiffre` = that of format 3 ‖ `">kalyna-128/256-xts>kuznyechik-xts>sm4-xts>aria-256-xts"`). Master key 7 × 64
  bytes: S1, S2, S3, then 32 + 32 bytes (data, tweak) per cipher; SM4 uses the first 16 of each. The number 6 stays in the header also during a conversion and
  with unreadable places; `zustand`, `karte` and `stellen` then say what is going on. Reference: `zusatzxts.py`, `kern/zusatzxts.h`.
- Format 5 stands in the header as long as there are unreadable places, during and after a conversion (`v_fertig` as in format 4).
  `stellen` = [[sector, count, kind], …], whole 4 KiB blocks, at most 1000 entries. Kind 0: plaintext is there, 1: ciphertext (each the opposite
  of its surroundings), 3: unknown (reading always reports an error). `nachtrag` = {wo: [[sector, count], …], mac}: these places are being
  rewritten right now, their new content is in the small journal (256 KiB from 3 MiB + 64 KiB of the administration). Without `stellen`
  the header says format 3 (or 4) again.
- Format 3 (current): master key 3 × 64 bytes. Every sector: first the real S1 for data (§4.4: root = key 1, context
  `"Tropfen-LW/S1-Daten"`, section = u64_be(sector number)), then XTS-AES-256 with key 2 (S2), then with key 3 (S3), tweak = sector number
  (`chiffre = "S1(1a-1d, Daten)>S2 aes-256-xts>S3 aes-256-xts"`). Key slots: `bund`, `wiederherstellung2`, `auto`, `datei` – no `passwort`, no
  48-digit key.
- Format 2 (22 Dec 2026 only, still opened): like format 3, but in two variants under the same number. With
  `chiffre = "S1>S2>S3 aes-256-xts"` the first layer is XTS-AES-256 too (key 1); with the value above it is format 3. What counts is always the
  field `chiffre`, which is covered by `mac`; if it does not fit the number or is unknown, the drive stays closed. Test values for both
  variants: `tests/vectors/laufwerk_alt.json`.
- Format 1 (old, still opened): master key 64 bytes, one XTS layer; slots `passwort`, `wiederherstellung` (48 digits = 16 bytes), `auto`,
  `datei`.

**Key slot** = `{id, art, name, zeit, salz (32 B), nonce (12 B), ct, kdf?}`; `ct` = AES-256-GCM(KEK, nonce, master key,
AAD = "Tropfen-LW|" ‖ uuid ‖ "|" ‖ id ‖ "|" ‖ art).
- `bund` (keyring): parts t1 = NFKC(Master S1), t2 = NFKC(Master S2), t3 = s3_secret(Master S3, additional key). For every stage i:
  s_i = HKDF(salz, "", "Tropfen-LW/bund/salz/S<i>")[:16]; k_i = Argon2id → scrypt (as for messages; S1/S2: Argon2id t=2, 125 MiB, p=4;
  S3: t=4, 320 MiB, p=4; scrypt N=2^17, r=8, p=1) with the label "Tropfen-LW/bund/S<i>". KEK = HKDF(k1 ‖ k2 ‖ k3, salz, "Tropfen-LW/bund/kek").
  One KEK out of all three: layers wrapped separately could be guessed one by one.
- `wiederherstellung2` (recovery key): 512 characters of the fixed alphabet `WH2_ALPHABET` (639 characters: GEN_ALPHABET, QWERTZ32, the letter
  and digit alphabets of S1, the legacy pool S5 – in this order, duplicates only once; new characters may only be appended). Reading: NFC (never
  NFKC), remove white space. KEK = HKDF(SHA-512(UTF-8), salz, "Tropfen-LW/wiederherstellung2").
- `auto`/`datei`: KEK = HKDF(secret ≥ 16 B, salz, "Tropfen-LW/<art>").

**Hidden compartment** (3.9.7, `geheimfach.py`): a second drive inside the free space at the end of a drive with exFAT, FAT32 or FAT16 – like the hidden
volume of VeraCrypt. It is an ordinary Tropfen drive (format 3 or 6) on a part of the outer data area that ends where the data area ends (Z); only its header
looks different, because nothing may show that it is there. The header is written twice, at Z − 64 KiB and at Z − 32 MiB, each time with other random values:
```
header (64 KiB) = salt(32) ‖ 4 places of 512 bytes ‖ random up to 4096 ‖ nonce(12) ‖ AES-256-GCM(HKDF(master, "", "Tropfen-LW/geheimfach/kopf"), nonce,
                  aad = "Tropfen-LW/geheimfach/kopf" ‖ the first 4096 bytes)(u32_le(length) ‖ header JSON as above ‖ zero bytes)
place           = nonce(12) ‖ AES-256-GCM(KEK, nonce, aad = "Tropfen-LW/geheimfach/platz")(u16_le(length) ‖ master key, padded to 448) ‖ random; an unused one is random
KEK             = HKDF(KEK of a `bund` or `wiederherstellung2` slot with this salt, salt, "Tropfen-LW/geheimfach/kek", 32)
```
Unlocking is always the same step: if the secret does not fit the outer drive, Tropfen tries it here, on EVERY drive, and otherwise says the same as always. Which
keyring is entered decides what opens. Before creating one, all free space of the outer drive is filled with random data. Nothing about it is in the
settings, the log or the outer header, and Windows sees the same disk identity both times. The header backup (192 KiB) always holds three parts: the outer header and
the 64 KiB of both places, whether something is there or not. Writing to the outer drive can overwrite the compartment; whoever enters both keyrings when
unlocking ("protect") gets a drive that refuses writes from there on instead (SCSI “write protected”). Limits: the operating system remembers opened files, and
somebody who can copy the drive several times sees that something changes in the free space.

**Converting without losing data**: shrink NTFS by 32 MiB (room for the administration), lock the partition exclusively (`FSCTL_LOCK_VOLUME`; if that
fails: message “in use” with the programs and Explorer windows; on request like `chkdsk /X`: `FSCTL_DISMOUNT_VOLUME`, then lock again – never
continue without a real lock), write header + beginning through the locked handle, partition type `045826eb-5fc4-44b8-b2ca-223fc7fb4a7b` +
hidden, then encrypt in the background in pieces of 16 MiB (after a power cut it continues at the same place).
- An allocated piece: read, encrypt, decrypt again as a check and compare, ciphertext into the journal (from 4 MiB of the administration), flush,
  journal header `offen = {start, anzahl, art: "geheim", mac}` (mac = HMAC over the SHA-256 of the ciphertext), flush, ciphertext to its place,
  flush, journal header with the new boundary, flush. An open step is repeated from the journal when unlocking. Decrypting (from the end to the
  beginning) works the same way; the journal then holds the old ciphertext.
- Allocation map (`karte = {id, gruendlich}` in the header, pages of 4 KiB from 20 MiB of the administration: id 8 B · number u32 · 0 u32 · 4048 B
  bits · HMAC-SHA-256 over "karte|" ‖ rest): bit i = 1 means piece i is in use. Empty pieces are overwritten with random data (“thorough”) or
  skipped (nothing to save there). Three sources, empty is only what all of them call empty: Windows (`FSCTL_GET_VOLUME_BITMAP`, shortly before
  locking – afterwards it no longer answers), then under the exclusive lock from the disk `$Bitmap` and all runs of all `$MFT` entries. Beginning
  and end always count as used. Everything is converted without a map if something does not fit: log (`$LogFile`) not closed, file system marked
  as faulty, a broken entry, Windows and the disk far apart, or shadow copies exist (their old contents lie in “empty” clusters).
  Rule for every write into an empty piece that has not been reached yet: first set the bit, write the page, flush – then the data. A page with
  a wrong HMAC counts as completely in use.
- “Remove Tropfen”: from now on note every write, let Windows flush everything, ask for the allocation, combine both; empty pieces stay as they
  are (ciphertext, i.e. random data). Also works in the middle of encrypting: the boundary stays, only the direction turns round (journal entry
  with `modus = entschluesseln`, then the header).
- Unreadable places: if a piece cannot be read, Tropfen reads it in parts of 64 KiB and, where it gets stuck, 4 KiB. What stays unreadable is left out
  (in the journal `offen.ohne`, later in the header `stellen`); with more than 768 KiB in one piece the conversion stops. At the very end every
  place gets one more try. If Windows writes to such a place, the new content first goes into the small journal, then the note `nachtrag` into
  the header, then to its place; afterwards the entry disappears.
- If the disk stops accepting data in the middle of a step, this piece waits: access to it reports an error, everything else continues, and the
  next step repeats it from the journal.
- If the journal is wrong when repeating (the disk had reported it as written and lost it in a power cut after all), the drive still opens. Tropfen
  compares every sector of the piece with the journal: equal means already ciphertext, equal to the decrypted journal means still plaintext – both
  are finished. Blocks holding anything else are not touched and count as unknown (kind 3) until they are written again.
- Writing the header: always over the older of the two copies first, flush, then over the other. If they differ when unlocking, Tropfen writes both
  again at once. An unreadable or wrong journal slot does not count, then the other one is used.

**Speed**: S1 → S2 → S3 per sector exists twice, in Python (`xts.Kaskade`, the reference) and in C (`laufwerk/kern/lwkern.c`, 64-bit Windows and
Linux only; four SHAKE-256 at once with AVX2, AES-NI). At every start both compute the same random data; if they differ or the library is missing,
Python does the work. Large requests run on several threads.

**Folders like BitLocker** (Windows; Linux the same with ext4, a mount point inside the folder, mode 0500 instead of the ACE, links, permissions and
times are kept): next to the folder there is `Name.tropfen.tlw` (hidden on Windows, format 3, header `art = "ordner"`, `ordner = path` when it was
created). The folder of a container is always the one next to it without the ending `.tropfen.tlw`, not the stored path – moving it or other drive
letters do no harm; if the file has another name, it is an ordinary drive. Unlocked: the volume of the Tropfen disk as an NTFS mount point INSIDE the
folder (`Add-PartitionAccessPath`, no letter). Locked: mount point removed, in the folder only `GESPERRT - mit Tropfen entsperren.txt` and
`desktop.ini` (both with the mark `[Tropfen-Ordner]` – only own files are ever deleted), folder ACE “Everyone: deny WD, AD, DC”. Converting:
inventory (size, mtime) → copy (robocopy) → take the disk offline and online again, so that reading really comes from the container → SHA-256
comparison of EVERY file → `ordner_zustand = kopiert` → delete only unchanged originals → `fertig` → mount inside the folder. Removing the
protection: copy back, compare, flush the disk (`FlushFileBuffers` on the volume or `syncfs`), only then delete the container. Refused: no NTFS,
network drives, links/junctions in the folder, “online only” files, cloud sync folders, Windows, program and Tropfen folders.
