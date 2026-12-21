# Tropfen – Format Specification (v3, app 3.9)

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
label = "Tropfen3/S1" or "Tropfen3/S2"
root  = chain(nfkc(master), SHA-256(label ‖ "/salt")[0:16], label, (2, 128000, 4), (2^17, 8, 1))
```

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

### 4.1 S1 – obfuscation layer (deterministic)
S1 maps text to text in four keyed steps derived from `root1` (§2.2) and, if the calendar is active, the day number:
1a lexicon (letters/digits → symbol alphabet, shift marker for upper case), 1b keyed permutation of the symbol alphabet,
1c keyed digraph substitution (calendar-dependent), 1d keyed 10-round Feistel network, columnar transposition and mask.
All keyed choices come from `KeyStream = SHAKE256(context ‖ label ‖ key ‖ counter)`. S1 alone is **not** encryption.
The normative definition is `tropfen/core/s1.py` (and `discord/src/core.js`, byte-identical); the deterministic
vectors in the test file (`"deterministic": true`) fix every detail.

### 4.2 S2
```
nonce   = random 24 bytes
key     = HKDF(root2, nonce, S2_CONTEXT ‖ "|msg", 32)
payload = 0x03 ‖ pad_len ‖ random(pad_len) ‖ UTF-8(S1 text)        pad_len ∈ [8, 64]
raw2    = nonce ‖ XC(key, nonce, aad = S2_CONTEXT)(payload)
S2_CONTEXT = "Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"
output  = Q32(raw2)            (if S2 is the highest stage)
```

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
and SHOULD reject (before running Argon2id) when the copies differ in more than 96 bits.

## 5. File container `.trpf`
Like messages, files ALWAYS go through S1 and S2 first and only then S3 (version 2, Tropfen 3.9.7): stage 2 = S1 + S2,
stage 3 = S1 + S2 + S3. Version 1 (3.4–3.9.6) had no S1 layer; decoders MUST still read it and MUST NOT write it.
```
head = "TRPF" ‖ version(0x02) ‖ stage(2|3) ‖ flags(bit0 = zlib per block) ‖ 0x00 ‖ u32_be(chunk = 1 MiB) ‖ n2(24)
       ‖ n1(24)                                   (version 1: no n1)
       [stage 3: salt3(32) ‖ n3(24)]
hh   = SHA-512("Tropfen3.4/Datei/head|" ‖ head)[0:32]
aad(i, last) = hh ‖ u64_be(i) ‖ (0x01 if last else 0x00)
k1   = HKDF(root1, n1, "Tropfen3.4/Datei/S1", 32)          (version 2)
k2   = HKDF(root2, n2, "Tropfen3.4/Datei/S2", 32)
stage 3: (ka, ks, kx, km) = §2.3 keys with salt3; each sub-keyed:
       k_aead = HKDF(ka, n3, "Tropfen3.4/Datei/S3|aead", 32), k_shake = …"|shake",32, k_aes = …"|aes",32, k_mac = …"|mac",64
block i (plaintext p, already zlib-compressed if flag set):
       version 2: p = p XOR SHAKE256("Tropfen3.4/Datei/S1|" ‖ k1 ‖ n1 ‖ u64_be(i), len(p))      (S1 for files)
       c = XC(k2, n2[0:16] ‖ u64_be(i), aad(i,last))(p)
       stage 3: d = c XOR SHAKE256(k_shake ‖ n3 ‖ u64_be(i), len(c))
                e = XC(k_aead, n3[0:16] ‖ u64_be(i), aad(i,last))(d)
                c = AESCTR(k_aes, SHA-256(n3 ‖ u64_be(i))[0:16])(e)
file = head ‖ for each block: u32_be(len(c)) ‖ c ‖ u32_be(0) ‖ [stage 3: HMAC-SHA-512(k_mac, "Tropfen3.4/Datei/mac|" ‖ head ‖ all records ‖ u32_be(0) ‖ u64_be(n_blocks))[0:32]]
```
Text S1 works on words and characters; binary data has none, so the file S1 layer is a keystream from Master S1. It
deliberately has no tag of its own: a guess for Master S1 can only be checked after S2 (and S3) are opened. If all
tags verify but block 0 is not valid JSON, decoders report "Master S1 wrong".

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
`fingerabdruck = upper(hex(SHA-256("Tropfen3/fingerprint|" ‖ lp(nfkc(m1), nfkc(m2), nfkc(m3), extra or "")))[0:16])` in groups of 4.
`pruefsumme = hex(SHA-256("Tropfen3/bundle|" ‖ canonical JSON of all other fields))[0:16]`, canonical = sorted keys,
separators `,` `:`, non-ASCII unescaped. Version 3 files use `s3_passphrase` and a bare-hex additional key.

## 7. Device sync vault (`tropfen-sync.trps`, 3.9)
```
head = {"format":"tropfen-sync","v":1,"kdf":"argon2id","t":3,"m":65536,"p":1,"salt":B64(16 bytes)}
key  = Argon2id(NFKC(password) UTF-8, salt, t, m KiB, p, 32)
ct   = XC(key, nonce24, aad = canon(head))(zlib(canon(state)))
file = canon(head ∪ {"nonce":B64(nonce24),"ct":B64(ct)}) ‖ "\n"
state = {"items": {ID: {"k":"bund","name":…,"bund":{keyring JSON without pruefsumme},"t":ms,"dev":"16 hex","del":false}
                  | {"k":"bund","name":…,"t":ms,"dev":…,"del":true}}}
ID   = "bund:" ‖ hex(SHA-256(UTF-8(lower(clean_name(name)))))[0:16]
```
`canon` = JSON with sorted keys, no whitespace, non-ASCII unescaped. Merge: for each ID keep the entry with the larger
`(t, dev)`; deletions travel as tombstones. Readers MUST bound `t ≤ 10`, `8192 ≤ m ≤ 1048576`, `p ≤ 8`.
Storage: a cloud-synced folder (plus conflict copies `tropfen-sync*.trps`), a secret GitHub gist (file `tropfen-sync.trps`),
a file in a private repository, or an HTTP server (`GET`/`PUT` with `ETag`/`If-Match`, see `tools/sync_server.py`).

## 8. One-time QR (keyring transfer, 3.9)
A static QR code (byte mode, error correction M; `tropfen/data/qr.py` = `discord/src/qr.js`, identical matrices) whose text is
```
https://chaosmax4-hash.github.io/tropfen/#qr1=<base64url(zlib(canon(body)))>          (no padding)
body = {"v":1,"id":hex(12 random bytes),"exp":unix seconds,"b":<keyring JSON object, §6>}
   or {"v":1,"id","exp","s":b64u(salt16),"n":b64u(nonce24),"c":b64u(ct)}            (with code)
ct   = XC(Argon2id(code, salt, t=3, m=65536 KiB, p=1, 32), nonce, aad = "Tropfen/qr1|" ‖ id ‖ "|" ‖ exp)(zlib(canon(keyring)))
code = 8 characters of ABCDEFGHJKLMNPQRSTUVWXYZ23456789, compared after removing everything but letters/digits, upper case
```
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
