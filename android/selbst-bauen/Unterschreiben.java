import java.io.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.security.interfaces.RSAPublicKey;
import java.util.*;
import java.util.regex.*;

/* Unterschrift für die Auto-Updates (3.9.7, Groks Prüfung: „Updates sind nicht unterschrieben“).
   Letzter Schritt von ALLES_BAUEN.bat (oder NUR_UNTERSCHREIBEN.bat), läuft nur auf dem eigenen PC:
       java Unterschreiben.java <Quelltext-Ordner> <src.zip> <Ordner mit den fertigen Paketen>
   Der geheime Schlüssel (keystore/tropfen.jks, derselbe wie für die APK) liegt nie bei GitHub. Wer das GitHub-Konto
   übernimmt, kann deshalb zwar Dateien austauschen, aber keine gültige UNTERSCHRIFT.txt dazu schreiben.

   Alle Pakete entstehen auf diesem PC, GitHub baut nichts. Darum wird auch nichts von dort geladen: Unterschrieben werden die
   Dateien, die hier im Ordner liegen und in SHA256SUMS.txt stehen – jede wird noch einmal nachgerechnet. Fehlt eine oder passt
   eine Prüfsumme nicht, entsteht gar keine Unterschrift.
   APKs fehlen in der Liste mit Absicht: Android prüft deren Unterschrift selbst.
   Rückgabe: 0 = UNTERSCHRIFT.txt geschrieben, 1 = Fehler. */
public class Unterschreiben {
    static final String ZEILE1 = "# Tropfen-Unterschrift v1", TRENNER = "# Unterschrift ";
    static final String ALTES_PASSWORT = "tropfen-android";      // öffentlich bekannt (stand im Quelltext), siehe build.gradle.kts und LIESMICH.txt

    public static void main(String[] a) {
        if (a.length != 3) { System.err.println("java Unterschreiben.java <Quelltext-Ordner> <src.zip> <Ordner mit den fertigen Paketen>"); System.exit(1); }
        try { System.out.println("Fertig: " + unterschreiben(Path.of(a[0]), Path.of(a[1]), Path.of(a[2]))); }
        catch (Exception e) { System.err.println("FEHLER: " + (e.getMessage() == null ? e : e.getMessage())); System.exit(1); }
    }

    static Path unterschreiben(Path src, Path zip, Path ordner) throws Exception {
        String version = Files.readString(src.resolve("tropfen/version.py")), ver = gruppe(version, "(?m)^VERSION = \"([0-9.]+)\"$");
        long neuester = Long.parseLong(gruppe(version, "(?m)^STAND = (\\d{10})\\b"));
        String commit = zipKommentar(zip);
        if (commit == null || !commit.matches("[0-9a-f]{40}")) throw new IOException("src.zip nennt keinen Commit (mit git archive aus einem Commit machen)");
        Path summen = ordner.resolve("SHA256SUMS.txt");
        if (!Files.isRegularFile(summen)) throw new IOException("SHA256SUMS.txt fehlt im Ordner " + ordner);
        Map<String, String> sha = new TreeMap<>(), stand = new HashMap<>();
        for (String z : Files.readString(summen).split("\\r?\\n")) {
            Matcher s = Pattern.compile("# Stand (\\d{10}) [ *](\\S+)\\s*").matcher(z), h = Pattern.compile("([0-9a-f]{64}) [ *](\\S+)\\s*").matcher(z);
            if (s.matches()) stand.put(s.group(2), s.group(1)); else if (h.matches()) sha.put(h.group(2), h.group(1));
        }
        StringBuilder liste = new StringBuilder(ZEILE1 + "\n# Version " + ver + "\n# Commit " + commit + "\n");
        int zahl = 0;
        for (var e : sha.entrySet()) {
            String name = e.getKey(), st = stand.get(name);
            if (name.endsWith(".apk") || name.equals("UNTERSCHRIFT.txt") || name.startsWith("SHA256SUMS")) continue;
            if (!name.matches("[\\w.()-]{1,120}")) throw new IOException("ungewoehnlicher Dateiname: " + name);
            Path datei = ordner.resolve(name);
            if (!Files.isRegularFile(datei)) throw new IOException(name + " steht in SHA256SUMS.txt, liegt aber nicht im Ordner");
            if (!e.getValue().equals(summe(datei))) throw new IOException(name + " passt nicht zu SHA256SUMS.txt (nach dem Bauen geaendert?)");
            if (st == null || Long.parseLong(st) > neuester) throw new IOException(name + ": Stand fehlt oder ist neuer als der Quelltext");
            System.out.println("  ok     " + name + "  (Stand " + st + ")");
            liste.append("# Stand ").append(st).append("  ").append(name).append("\n").append(e.getValue()).append("  ").append(name).append("\n");
            zahl++;
        }
        if (zahl == 0) throw new IOException("Im Ordner liegt kein Paket zum Unterschreiben");
        byte[] nachricht = liste.toString().getBytes(StandardCharsets.UTF_8);
        KeyStore.PrivateKeyEntry k = schluessel(src);
        Signature s = Signature.getInstance("SHA256withRSA"); s.initSign(k.getPrivateKey()); s.update(nachricht); byte[] sig = s.sign();
        // Gegenprobe mit dem öffentlichen Schlüssel, der fest in Tropfen steht – sonst würde kein Programm die Unterschrift annehmen
        BigInteger n = new BigInteger(gruppe(Files.readString(src.resolve("tropfen/data/unterschrift.py")), "(?s)N = int\\(\"([0-9a-f\"\\s]+)\", 16\\)").replaceAll("[^0-9a-f]", ""), 16);
        RSAPublicKey pub = (RSAPublicKey) k.getCertificate().getPublicKey();
        if (!pub.getModulus().equals(n) || pub.getPublicExponent().intValue() != 65537) throw new IOException("tropfen.jks passt nicht zum Schluessel in tropfen/data/unterschrift.py");
        s.initVerify(pub); s.update(nachricht); if (!s.verify(sig)) throw new IOException("Unterschrift laesst sich nicht pruefen");
        liste.append(TRENNER).append("RSA-").append(n.bitLength()).append(" SHA-256\n").append(Base64.getEncoder().encodeToString(sig)).append("\n");
        Path out = ordner.resolve("UNTERSCHRIFT.txt"), neu = ordner.resolve("UNTERSCHRIFT.txt.neu");
        Files.writeString(neu, liste); Files.move(neu, out, StandardCopyOption.REPLACE_EXISTING);
        System.out.println(zahl + " Paket(e) unterschrieben (Tropfen " + ver + ", Commit " + commit.substring(0, 7) + ").");
        return out;
    }

    static KeyStore.PrivateKeyEntry schluessel(Path src) throws Exception {
        File jks = src.resolve("android/keystore/tropfen.jks").toFile();
        if (!jks.isFile()) throw new IOException("Tropfen-Schluessel fehlt (keystore\\tropfen.jks neben APK_BAUEN.bat)");
        Properties p = new Properties(); Path pf = src.resolve("android/keystore/keystore.properties");
        if (Files.isRegularFile(pf)) try (InputStream in = Files.newInputStream(pf)) { p.load(in); }
        String sp = umgebung("TROPFEN_KEYSTORE_PASSWORD", p.getProperty("storePassword", ALTES_PASSWORT)), kp = umgebung("TROPFEN_KEY_PASSWORD", p.getProperty("keyPassword", sp));
        KeyStore ks = KeyStore.getInstance(jks, sp.toCharArray());
        return (KeyStore.PrivateKeyEntry) ks.getEntry("tropfen", new KeyStore.PasswordProtection(kp.toCharArray()));
    }

    static String summe(Path datei) throws Exception {
        MessageDigest d = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(datei)) { byte[] b = new byte[1 << 20]; for (int n; (n = in.read(b)) > 0; ) d.update(b, 0, n); }
        return String.format("%064x", new BigInteger(1, d.digest()));      // geht auch mit Java 11
    }

    static String zipKommentar(Path zip) throws IOException { try (var z = new java.util.zip.ZipFile(zip.toFile())) { return z.getComment(); } }
    static String umgebung(String name, String sonst) { String v = System.getenv(name); return v == null || v.isEmpty() ? sonst : v; }
    static String gruppe(String text, String rx) throws IOException { Matcher m = Pattern.compile(rx).matcher(text); if (!m.find()) throw new IOException("nicht gefunden: " + rx); return m.group(1); }
}
