import java.io.*;
import java.math.BigInteger;
import java.net.URI;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.security.cert.*;
import java.security.interfaces.RSAPublicKey;
import java.time.Duration;
import java.util.*;
import java.util.regex.*;

/* Unterschrift für die Auto-Updates (3.9.7, Groks Prüfung: „Updates sind nicht unterschrieben“).
   Letzter Schritt von APK_BAUEN.bat, läuft nur auf dem eigenen PC:
       java Unterschreiben.java <Quelltext-Ordner> <src.zip> <Zielordner>
   Der geheime Schlüssel (keystore/tropfen.jks, derselbe wie für die APK) liegt nie bei GitHub. Wer das GitHub-Konto
   übernimmt, kann deshalb zwar Dateien austauschen, aber keine gültige UNTERSCHRIFT.txt dazu schreiben.

   Unterschrieben wird nicht blind: Für jedes Paket aus SHA256SUMS.txt des Releases muss GitHubs Herkunftsnachweis
   (Sigstore) belegen, dass genau diese Datei von den Abläufen pc-pakete.yml/release.yml dieses Repositorys aus genau dem
   Commit gebaut wurde, der hier in src.zip liegt (git archive schreibt ihn als Kommentar hinein). Geprüft werden die
   Zertifikatskette bis zur festen Sigstore-Wurzel, die Zeit, die Unterschrift des Nachweises, Repository, Ablauf, Commit,
   Dateiname und Prüfsumme. Nicht geprüft wird der Eintrag im öffentlichen Rekor-Verzeichnis (nur seine Zeitangabe benutzt).
   APKs fehlen in der Liste mit Absicht: Android prüft deren Unterschrift selbst.
   Rückgabe: 0 = UNTERSCHRIFT.txt geschrieben, 3 = Pakete (noch) nicht da oder aus anderem Stand, 1 = Fehler. */
public class Unterschreiben {
    static final String REPO = "chaosmax4-hash/tropfen", REPO_NR = "1480997229", ZEILE1 = "# Tropfen-Unterschrift v1", TRENNER = "# Unterschrift ";
    static final String WEB = umgebung("TROPFEN_TEST_WEB", "https://github.com"), API = umgebung("TROPFEN_TEST_API", "https://api.github.com");
    static final String ALTES_PASSWORT = "tropfen-android";      // öffentlich bekannt (stand im Quelltext), siehe build.gradle.kts und LIESMICH.txt
    // Sigstore (fulcio.sigstore.dev) aus trusted_root.json: Wurzel SHA-256 3ba7b6cc…4680c1, Zwischenstelle 15d79534…7efe47
    static final String WURZEL = "MIIB9zCCAXygAwIBAgIUALZNAPFdxHPwjeDloDwyYChAO/4wCgYIKoZIzj0EAwMwKjEVMBMGA1UEChMMc2lnc3RvcmUuZGV2MREwDwYDVQQDEwhzaWdzdG9yZTAeFw0yMTEwMDcxMzU2NTlaFw0zMTEwMDUxMzU2NThaMCoxFTATBgNVBAoTDHNpZ3N0b3JlLmRldjERMA8GA1UEAxMIc2lnc3RvcmUwdjAQBgcqhkjOPQIBBgUrgQQAIgNiAAT7XeFT4rb3PQGwS4IajtLk3/OlnpgangaBclYpsYBr5i+4ynB07ceb3LP0OIOZdxexX69c5iVuyJRQ+Hz05yi+UF3uBWAlHpiS5sh0+H2GHE7SXrk1EC5m1Tr19L9gg92jYzBhMA4GA1UdDwEB/wQEAwIBBjAPBgNVHRMBAf8EBTADAQH/MB0GA1UdDgQWBBRYwB5fkUWlZql6zJChkyLQKsXF+jAfBgNVHSMEGDAWgBRYwB5fkUWlZql6zJChkyLQKsXF+jAKBggqhkjOPQQDAwNpADBmAjEAj1nHeXZp+13NWBNa+EDsDP8G1WWg1tCMWP/WHPqpaVo0jhsweNFZgSs0eE7wYI4qAjEA2WB9ot98sIkoF3vZYdd3/VtWB5b9TNMea7Ix/stJ5TfcLLeABLE4BNJOsQ4vnBHJ";
    static final String ZWISCHEN = "MIICGjCCAaGgAwIBAgIUALnViVfnU0brJasmRkHrn/UnfaQwCgYIKoZIzj0EAwMwKjEVMBMGA1UEChMMc2lnc3RvcmUuZGV2MREwDwYDVQQDEwhzaWdzdG9yZTAeFw0yMjA0MTMyMDA2MTVaFw0zMTEwMDUxMzU2NThaMDcxFTATBgNVBAoTDHNpZ3N0b3JlLmRldjEeMBwGA1UEAxMVc2lnc3RvcmUtaW50ZXJtZWRpYXRlMHYwEAYHKoZIzj0CAQYFK4EEACIDYgAE8RVS/ysH+NOvuDZyPIZtilgUF9NlarYpAd9HP1vBBH1U5CV77LSS7s0ZiH4nE7Hv7ptS6LvvR/STk798LVgMzLlJ4HeIfF3tHSaexLcYpSASr1kS0N/RgBJz/9jWCiXno3sweTAOBgNVHQ8BAf8EBAMCAQYwEwYDVR0lBAwwCgYIKwYBBQUHAwMwEgYDVR0TAQH/BAgwBgEB/wIBADAdBgNVHQ4EFgQU39Ppz1YkEZb5qNjpKFWixi4YZD8wHwYDVR0jBBgwFoAUWMAeX5FFpWapesyQoZMi0CrFxfowCgYIKoZIzj0EAwMDZwAwZAIwPCsQK4DYiZYDPIaDi5HFKnfxXx6ASSVmERfsynYBiX2X6SJRnZU84/9DZdnFvvxmAjBOt6QpBlc4J/0DxvkTCqpclvziL6BCCPnjdlIB3Pu3BxsPmygUY7Ii2zbdCdliiow=";

    @SuppressWarnings("serial") static class NochNicht extends Exception { NochNicht(String s) { super(s); } }

    public static void main(String[] a) {
        if (a.length != 3) { System.err.println("java Unterschreiben.java <Quelltext-Ordner> <src.zip> <Zielordner>"); System.exit(1); }
        try { System.out.println("Fertig: " + unterschreiben(Path.of(a[0]), Path.of(a[1]), Path.of(a[2]))); }
        catch (NochNicht e) { System.out.println(e.getMessage()); System.exit(3); }
        catch (Exception e) { System.err.println("FEHLER: " + e); System.exit(1); }
    }

    static Path unterschreiben(Path src, Path zip, Path ziel) throws Exception {
        String ver = gruppe(Files.readString(src.resolve("tropfen/version.py")), "(?m)^VERSION = \"([0-9.]+)\"$");
        String commit = zipKommentar(zip);
        if (commit == null || !commit.matches("[0-9a-f]{40}")) throw new IOException("src.zip nennt keinen Commit (mit git archive aus einem Commit machen)");
        byte[] summen = holen(WEB + "/" + REPO + "/releases/download/v" + ver + "/SHA256SUMS.txt");
        if (summen == null) throw new NochNicht("Das Release v" + ver + " hat noch keine SHA256SUMS.txt - spaeter noch einmal.");
        Map<String, String> sha = new TreeMap<>(), stand = new HashMap<>();
        for (String z : new String(summen, StandardCharsets.UTF_8).split("\\r?\\n")) {
            Matcher s = Pattern.compile("# Stand (\\d{10}) [ *](\\S+)\\s*").matcher(z), h = Pattern.compile("([0-9a-f]{64}) [ *](\\S+)\\s*").matcher(z);
            if (s.matches()) stand.put(s.group(2), s.group(1)); else if (h.matches()) sha.put(h.group(2), h.group(1));
        }
        StringBuilder liste = new StringBuilder(ZEILE1 + "\n# Version " + ver + "\n# Commit " + commit + "\n");
        int gut = 0, offen = 0;
        for (var e : sha.entrySet()) {
            String name = e.getKey();
            if (name.endsWith(".apk") || name.equals("UNTERSCHRIFT.txt") || name.startsWith("SHA256SUMS")) continue;
            String grund = stand.containsKey(name) ? nachweis(name, e.getValue(), commit, ver) : "ohne Stand (aeltere Datei)";
            System.out.println((grund == null ? "  ok     " : "  offen  ") + name + (grund == null ? "" : "  - " + grund));
            if (grund != null) { offen++; continue; }
            liste.append("# Stand ").append(stand.get(name)).append("  ").append(name).append("\n").append(e.getValue()).append("  ").append(name).append("\n");
            gut++;
        }
        if (gut == 0) throw new NochNicht("Noch kein Paket im Release v" + ver + " ist aus diesem Stand (" + commit.substring(0, 7) + ") gebaut - spaeter noch einmal.");
        if (offen > 0) System.out.println(offen + " Datei(en) ohne passenden Herkunftsnachweis bleiben ohne Unterschrift (Updates dafuer warten).");
        byte[] nachricht = liste.toString().getBytes(StandardCharsets.UTF_8);
        KeyStore.PrivateKeyEntry k = schluessel(src);
        Signature s = Signature.getInstance("SHA256withRSA"); s.initSign(k.getPrivateKey()); s.update(nachricht); byte[] sig = s.sign();
        // Gegenprobe mit dem öffentlichen Schlüssel, der fest in Tropfen steht – sonst würde kein Programm die Unterschrift annehmen
        BigInteger n = new BigInteger(gruppe(Files.readString(src.resolve("tropfen/data/unterschrift.py")), "(?s)N = int\\(\"([0-9a-f\"\\s]+)\", 16\\)").replaceAll("[^0-9a-f]", ""), 16);
        RSAPublicKey pub = (RSAPublicKey) k.getCertificate().getPublicKey();
        if (!pub.getModulus().equals(n) || pub.getPublicExponent().intValue() != 65537) throw new IOException("tropfen.jks passt nicht zum Schluessel in tropfen/data/unterschrift.py");
        s.initVerify(pub); s.update(nachricht); if (!s.verify(sig)) throw new IOException("Unterschrift laesst sich nicht pruefen");
        liste.append(TRENNER).append("RSA-").append(n.bitLength()).append(" SHA-256\n").append(Base64.getEncoder().encodeToString(sig)).append("\n");
        Path out = ziel.resolve("UNTERSCHRIFT.txt"), neu = ziel.resolve("UNTERSCHRIFT.txt.neu");
        Files.writeString(neu, liste); Files.move(neu, out, StandardCopyOption.REPLACE_EXISTING);
        System.out.println(gut + " Paket(e) unterschrieben (Tropfen " + ver + ", Commit " + commit.substring(0, 7) + ").");
        return out;
    }

    static KeyStore.PrivateKeyEntry schluessel(Path src) throws Exception {
        File jks = src.resolve("android/keystore/tropfen.jks").toFile();
        Properties p = new Properties(); Path pf = src.resolve("android/keystore/keystore.properties");
        if (Files.isRegularFile(pf)) try (InputStream in = Files.newInputStream(pf)) { p.load(in); }
        String sp = umgebung("TROPFEN_KEYSTORE_PASSWORD", p.getProperty("storePassword", ALTES_PASSWORT)), kp = umgebung("TROPFEN_KEY_PASSWORD", p.getProperty("keyPassword", sp));
        KeyStore ks = KeyStore.getInstance(jks, sp.toCharArray());
        return (KeyStore.PrivateKeyEntry) ks.getEntry("tropfen", new KeyStore.PasswordProtection(kp.toCharArray()));
    }

    // ---------------------------------------------------------------- Herkunftsnachweis
    /** null = belegt; sonst der Grund, warum nicht. */
    static String nachweis(String name, String sha, String commit, String ver) throws Exception {
        byte[] b = holen(API + "/repos/" + REPO + "/attestations/sha256:" + sha);
        if (b == null) return "kein Herkunftsnachweis";
        String grund = "kein Herkunftsnachweis";
        for (Object a : (List<?>) ((Map<?, ?>) new Json(new String(b, StandardCharsets.UTF_8)).alles()).get("attestations")) {
            try { grund = pruefen((Map<?, ?>) ((Map<?, ?>) a).get("bundle"), name, sha, commit, ver); if (grund == null) return null; }
            catch (GeneralSecurityException | RuntimeException e) { grund = "Nachweis ungueltig (" + e.getMessage() + ")"; }
        }
        return grund;
    }

    static String pruefen(Map<?, ?> bundle, String name, String sha, String commit, String ver) throws GeneralSecurityException, IOException {
        Map<?, ?> vm = (Map<?, ?>) bundle.get("verificationMaterial"), env = (Map<?, ?>) bundle.get("dsseEnvelope");
        CertificateFactory cf = CertificateFactory.getInstance("X.509");
        X509Certificate leaf = zert(cf, (String) ((Map<?, ?>) vm.get("certificate")).get("rawBytes"));
        // Zeit des Eintrags im Verzeichnis: das Zertifikat gilt nur etwa 10 Minuten, in dieser Zeit muss unterschrieben worden sein
        Date zeit = new Date(Long.parseLong(String.valueOf(((Map<?, ?>) ((List<?>) vm.get("tlogEntries")).get(0)).get("integratedTime"))) * 1000L);
        PKIXParameters pp = new PKIXParameters(Set.of(new TrustAnchor(zert(cf, WURZEL), null))); pp.setRevocationEnabled(false); pp.setDate(zeit);
        CertPathValidator.getInstance("PKIX").validate(cf.generateCertPath(List.of(leaf, zert(cf, ZWISCHEN))), pp);
        if (leaf.getExtendedKeyUsage() == null || !leaf.getExtendedKeyUsage().contains("1.3.6.1.5.5.7.3.3")) return "Zertifikat ist nicht zum Unterschreiben von Programmen";
        // Wer hat gebaut? (Fulcio-Kennungen 1.3.6.1.4.1.57264.1.x)
        String ablauf = "https://github.com/" + REPO + "/.github/workflows/", wer = "";
        for (List<?> san : leaf.getSubjectAlternativeNames()) if (Integer.valueOf(6).equals(san.get(0))) wer = String.valueOf(san.get(1));
        if (!wer.matches(Pattern.quote(ablauf) + "(pc-pakete|release)\\.yml@refs/(heads/main|tags/v" + Pattern.quote(ver) + ")")) return "anderer Ablauf: " + wer;
        if (!"https://token.actions.githubusercontent.com".equals(feld(leaf, 8)) || !"github-hosted".equals(feld(leaf, 11))
            || !("https://github.com/" + REPO).equals(feld(leaf, 12)) || !REPO_NR.equals(feld(leaf, 15))) return "anderer Aussteller oder anderes Repository";
        if (!commit.equals(feld(leaf, 13)) || !commit.equals(feld(leaf, 19))) return "aus anderem Commit gebaut (" + String.valueOf(feld(leaf, 13)).substring(0, 7) + ")";
        // Unterschrift des Nachweises (DSSE)
        String typ = (String) env.get("payloadType"); byte[] inhalt = Base64.getDecoder().decode((String) env.get("payload"));
        ByteArrayOutputStream pae = new ByteArrayOutputStream();
        pae.write(("DSSEv1 " + typ.getBytes(StandardCharsets.UTF_8).length + " " + typ + " " + inhalt.length + " ").getBytes(StandardCharsets.UTF_8)); pae.write(inhalt);
        Signature s = Signature.getInstance("SHA256withECDSA"); s.initVerify(leaf.getPublicKey()); s.update(pae.toByteArray());
        if (!s.verify(Base64.getDecoder().decode((String) ((Map<?, ?>) ((List<?>) env.get("signatures")).get(0)).get("sig")))) return "Unterschrift des Nachweises stimmt nicht";
        Map<?, ?> st = (Map<?, ?>) new Json(new String(inhalt, StandardCharsets.UTF_8)).alles();
        if (!"https://slsa.dev/provenance/v1".equals(st.get("predicateType"))) return "anderer Nachweis-Typ";
        for (Object o : (List<?>) st.get("subject")) if (name.equals(((Map<?, ?>) o).get("name")) && sha.equals(((Map<?, ?>) ((Map<?, ?>) o).get("digest")).get("sha256"))) return null;
        return "Nachweis nennt diese Datei nicht";
    }

    static X509Certificate zert(CertificateFactory cf, String b64) throws CertificateException {
        return (X509Certificate) cf.generateCertificate(new ByteArrayInputStream(Base64.getDecoder().decode(b64)));
    }

    /** Text einer Fulcio-Erweiterung: OCTET STRING { UTF8String } */
    static String feld(X509Certificate c, int nr) {
        byte[] v = c.getExtensionValue("1.3.6.1.4.1.57264.1." + nr); if (v == null) return null;
        byte[] innen = der(v, 0x04); byte[] t = innen == null ? null : der(innen, 0x0c);
        return t == null ? null : new String(t, StandardCharsets.UTF_8);
    }

    static byte[] der(byte[] v, int typ) {
        if (v.length < 2 || (v[0] & 255) != typ) return null;
        int n = v[1] & 255, p = 2;
        if (n >= 128) { int k = n & 127; if (k < 1 || k > 3 || v.length < 2 + k) return null; n = 0; for (int i = 0; i < k; i++) n = n << 8 | v[p++] & 255; }
        return p + n == v.length ? Arrays.copyOfRange(v, p, p + n) : null;
    }

    // ---------------------------------------------------------------- Kleinkram
    static final HttpClient HTTP = HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NORMAL).connectTimeout(Duration.ofSeconds(30))
        .proxy(java.net.ProxySelector.getDefault()).build();

    /** Datei laden (höchstens 8 MB); null = gibt es nicht (404). */
    static byte[] holen(String url) throws Exception {
        HttpResponse<InputStream> r = HTTP.send(HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(60)).header("User-Agent", "Tropfen-Unterschreiben").build(), HttpResponse.BodyHandlers.ofInputStream());
        try (InputStream in = r.body()) {
            if (r.statusCode() == 404) return null;
            if (r.statusCode() != 200) throw new IOException("GitHub antwortet mit " + r.statusCode() + " (" + url.substring(0, Math.min(90, url.length())) + ")");
            byte[] b = in.readNBytes((8 << 20) + 1); if (b.length > 8 << 20) throw new IOException("Antwort zu gross"); return b;
        }
    }

    static String zipKommentar(Path zip) throws IOException { try (var z = new java.util.zip.ZipFile(zip.toFile())) { return z.getComment(); } }
    static String umgebung(String name, String sonst) { String v = System.getenv(name); return v == null || v.isEmpty() ? sonst : v; }
    static String gruppe(String text, String rx) throws IOException { Matcher m = Pattern.compile(rx).matcher(text); if (!m.find()) throw new IOException("nicht gefunden: " + rx); return m.group(1); }

    /** Kleiner JSON-Leser (Java hat keinen eingebaut): Objekt → Map, Liste → List, Zahl/true/false/null → Text. */
    static class Json {
        final String s; int p = 0;
        Json(String s) { this.s = s; }
        Object alles() { Object o = wert(0); leer(); if (p != s.length()) throw new IllegalArgumentException("JSON"); return o; }
        void leer() { while (p < s.length() && " \t\r\n".indexOf(s.charAt(p)) >= 0) p++; }
        char zeichen() { if (p >= s.length()) throw new IllegalArgumentException("JSON"); return s.charAt(p); }
        void muss(char c) { leer(); if (zeichen() != c) throw new IllegalArgumentException("JSON"); p++; }
        Object wert(int tief) {
            if (tief > 60) throw new IllegalArgumentException("JSON zu tief");
            leer(); char c = zeichen();
            if (c == '{') { p++; Map<String, Object> m = new HashMap<>(); leer(); if (zeichen() == '}') { p++; return m; }
                while (true) { leer(); String k = text(); muss(':'); if (m.containsKey(k)) throw new IllegalArgumentException("JSON doppelt"); m.put(k, wert(tief + 1)); leer(); if (zeichen() == ',') { p++; continue; } muss('}'); return m; } }
            if (c == '[') { p++; List<Object> l = new ArrayList<>(); leer(); if (zeichen() == ']') { p++; return l; }
                while (true) { l.add(wert(tief + 1)); leer(); if (zeichen() == ',') { p++; continue; } muss(']'); return l; } }
            if (c == '"') return text();
            int a = p; while (p < s.length() && ",]} \t\r\n".indexOf(s.charAt(p)) < 0) p++;
            String w = s.substring(a, p); if (!w.matches("true|false|null|-?\\d+(\\.\\d+)?([eE][+-]?\\d+)?")) throw new IllegalArgumentException("JSON"); return w;
        }
        String text() {
            if (zeichen() != '"') throw new IllegalArgumentException("JSON"); p++;
            StringBuilder b = new StringBuilder();
            while (true) {
                char c = zeichen(); p++;
                if (c == '"') return b.toString();
                if (c != '\\') { b.append(c); continue; }
                char d = zeichen(); p++;
                int i = "\"\\/bfnrt".indexOf(d);
                if (i >= 0) b.append("\"\\/\b\f\n\r\t".charAt(i));
                else if (d == 'u') { b.append((char) Integer.parseInt(s.substring(p, p + 4), 16)); p += 4; } else throw new IllegalArgumentException("JSON");
            }
        }
    }
}
