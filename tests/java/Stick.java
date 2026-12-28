package de.tropfen.app;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Random;

/** Ein USB-Stick zum Prüfen von Massenspeicher.java: spielt „Bulk-Only Transport“ und die SCSI-Befehle nach, mit den Eigenheiten echter Sticks. Läuft auf jedem Rechner (tests/test_usbstick397.py) */
final class Stick implements Massenspeicher.Leitung {
    final int bs;
    final long sektoren;
    final HashMap<Long, byte[]> platte = new HashMap<>();
    final ArrayDeque<byte[]> antwort = new ArrayDeque<>();
    boolean leeresPaket, haeltAn, kenntSichernNicht, schluckt, schutz, kaputteAntwort, ohneLun, weg;
    int anlauf, fehlerBei = -1, neustarts, befehle, gesichert, faecher = 1, defekt = -1, phase = -1;
    private boolean haltEin, haltAus, neuigkeit = true;
    private int sinn, marke, laenge, status;
    private byte[] cdb;
    private byte[] herein;
    private int da;

    Stick(int bs, long sektoren) {
        this.bs = bs;
        this.sektoren = sektoren;
    }

    private void nein(int art, int genau) {
        sinn = art << 16 | genau;
        status = 1;
    }

    @Override
    public int hin(byte[] d, int ab, int n, int ms) {
        if (weg || haltAus) return -1;
        if (cdb == null || herein == null) return befehl(Arrays.copyOfRange(d, ab, ab + n));
        System.arraycopy(d, ab, herein, da, n);
        da += n;
        if (da == herein.length) {
            schreiben();
            fertig();
        }
        return n;
    }

    private int befehl(byte[] b) {
        ByteBuffer x = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        if (b.length != 31 || x.getInt(0) != 0x43425355) {
            haltAus = haltEin = true;                                // unverständlich: hält beide Seiten an, bis zum Neustart
            return -1;
        }
        befehle++;
        marke = x.getInt(4);
        laenge = x.getInt(8);
        cdb = Arrays.copyOfRange(b, 15, 15 + b[14]);
        herein = null;
        da = 0;
        status = 0;
        antwort.clear();
        int lun = b[13];
        if (befehle == fehlerBei) {                                  // ein Wackler: Die Antwort bleibt aus
            cdb = null;
            return 31;
        }
        int op = cdb[0] & 0xFF;
        byte[] heraus = null;
        if (op == 0x12) {
            heraus = new byte[36];
            heraus[4] = 31;
            byte[] name = "Probe   Stick 3.0       1.00".getBytes();
            System.arraycopy(name, 0, heraus, 8, name.length);
        } else if (op == 0x03) {
            heraus = new byte[18];
            heraus[0] = 0x70;
            heraus[2] = (byte) (sinn >> 16);
            heraus[7] = 10;
            heraus[12] = (byte) (sinn >> 8);
            heraus[13] = (byte) sinn;
            sinn = 0;
        } else if (neuigkeit) {
            neuigkeit = false;
            nein(6, 0x2900);
        } else if (lun != faecher - 1) nein(2, 0x3A00);              // die vorderen Fächer sind leer
        else if (anlauf > 0) {
            anlauf--;
            nein(2, 0x0401);
        } else if (op == 0x25) {
            heraus = ByteBuffer.allocate(8).putInt((int) Math.min(0xFFFFFFFFL, sektoren - 1)).putInt(bs).array();
        } else if (op == 0x9E) {
            heraus = ByteBuffer.allocate(32).putLong(sektoren - 1).putInt(bs).array();
        } else if (op == 0x1A) {
            heraus = new byte[] {3, 0, (byte) (schutz ? 0x80 : 0), 0};
        } else if (op == 0x28 || op == 0x88 || op == 0x2A || op == 0x8A) {
            ByteBuffer c = ByteBuffer.wrap(cdb);
            long s = op >= 0x80 ? c.getLong(2) : c.getInt(2) & 0xFFFFFFFFL;
            int n = op >= 0x80 ? c.getInt(10) : c.getShort(7) & 0xFFFF;
            if (s + n > sektoren || n * bs != laenge) nein(5, 0x2100);
            else if ((op & 0x0F) == 0x0A) {
                if (schutz) nein(7, 0x2700);
                else herein = new byte[laenge];
            } else if (defekt >= s && defekt < s + n) nein(3, 0x1100);
            else {
                heraus = new byte[laenge];
                for (int i = 0; i < n; i++) if (platte.containsKey(s + i)) System.arraycopy(platte.get(s + i), 0, heraus, i * bs, bs);
            }
        } else if (op == 0x35) {
            if (schluckt) {
                cdb = null;
                return 31;
            }
            if (kenntSichernNicht) nein(5, 0x2000);
            else gesichert++;
        } else if (op != 0) nein(5, 0x2000);
        if (herein != null) return 31;
        if (heraus != null && laenge > 0) {
            byte[] h = Arrays.copyOf(heraus, Math.min(heraus.length, laenge));
            for (int i = 0; i < h.length; i += 512) antwort.add(Arrays.copyOfRange(h, i, Math.min(h.length, i + 512)));
            if (h.length < laenge && haeltAn) antwort.add(new byte[0]);      // Marke für „hält an“
        } else if (laenge > 0 && haeltAn) antwort.add(new byte[0]);
        fertig();
        return 31;
    }

    private void schreiben() {
        ByteBuffer c = ByteBuffer.wrap(cdb);
        long s = (cdb[0] & 0xFF) >= 0x80 ? c.getLong(2) : c.getInt(2) & 0xFFFFFFFFL;
        for (int i = 0; i < herein.length / bs; i++) platte.put(s + i, Arrays.copyOfRange(herein, i * bs, (i + 1) * bs));
        herein = null;
    }

    private void fertig() {
        ByteBuffer a = ByteBuffer.allocate(13).order(ByteOrder.LITTLE_ENDIAN);
        a.putInt(0x53425355).putInt(kaputteAntwort ? marke + 7 : marke).putInt(0).put((byte) (befehle == phase ? 2 : status));
        kaputteAntwort = false;
        if (leeresPaket) antwort.add(new byte[] {});
        antwort.add(a.array());
        cdb = null;
    }

    @Override
    public int her(byte[] d, int ab, int n, int ms) {
        if (weg || haltEin || antwort.isEmpty()) return -1;
        int r = 0;
        while (r < n && !antwort.isEmpty()) {
            byte[] p = antwort.peek();
            if (p.length == 0) {
                antwort.poll();
                if (haeltAn) {
                    haltEin = true;
                    return r > 0 ? r : -1;
                }
                return r;
            }
            if (p.length > n - r) return -1;                         // mehr als Platz ist
            antwort.poll();
            System.arraycopy(p, 0, d, ab + r, p.length);
            r += p.length;
            if (p.length < 512) break;                               // ein kurzes Paket beendet die Übertragung
        }
        return r;
    }

    @Override
    public void frei(boolean ein) {
        if (ein) haltEin = false;
        else haltAus = false;
    }

    @Override
    public void neustart() {
        neustarts++;
        antwort.clear();
        cdb = null;
        herein = null;
        neuigkeit = true;
    }

    @Override
    public int letzteLun() { return ohneLun ? 0 : faecher - 1; }

    // ---------------------------------------------------------------- Prüfungen
    static int fehler;

    static void ok(boolean gut, String was) {
        System.out.println((gut ? "PASS " : "FAIL ") + was);
        if (!gut) fehler++;
    }

    interface Einstellen { void tun(Stick s); }

    static void rund(String was, int bs, long sektoren, int stueck, Einstellen e) {
        try {
            Stick s = new Stick(bs, sektoren);
            e.tun(s);
            Massenspeicher m = new Massenspeicher(s, stueck);
            m.starten();
            Random z = new Random(7);
            byte[] a = new byte[bs * 300], b = new byte[bs];
            z.nextBytes(a);
            z.nextBytes(b);
            m.schreiben(5, a);
            m.schreiben(sektoren - 1, b);
            m.sichern();
            m.sichern();
            boolean gut = Arrays.equals(m.lesen(5, 300), a) && Arrays.equals(m.lesen(sektoren - 1, 1), b) && Arrays.equals(m.lesen(4, 1), new byte[bs]) && m.bs == bs && m.sektoren == sektoren && !m.nurLesen && m.name.equals("Probe Stick 3.0");
            ok(gut, was + " (" + s.befehle + " Befehle, " + s.neustarts + " Neustarts)");
        } catch (Exception x) {
            ok(false, was + ": " + x);
        }
    }

    static String wirft(Einstellen e, boolean lesen) {
        Stick s = new Stick(512, 4096);
        Massenspeicher m = new Massenspeicher(s, 16384);
        try {
            m.starten();
            e.tun(s);
            if (lesen) m.lesen(0, 64);
            else m.schreiben(0, new byte[512 * 64]);
            return "";
        } catch (IOException x) {
            return x.getMessage();
        }
    }

    public static void main(String[] args) {
        rund("gewöhnlicher Stick", 512, 1 << 21, 1 << 16, s -> { });
        rund("altes Android: 16 KB auf einmal", 512, 1 << 21, 1 << 14, s -> { });
        rund("Festplatte mit 4096er Sektoren", 4096, 1 << 20, 1 << 16, s -> { });
        rund("über 2 TB", 512, 6L << 30, 1 << 16, s -> { });
        rund("genau an der Grenze von 2 TB", 512, 1L << 32, 1 << 16, s -> { });
        rund("leere Pakete vor der Antwort", 512, 1 << 21, 1 << 16, s -> s.leeresPaket = true);
        rund("hält an, statt aufzufüllen", 512, 1 << 21, 1 << 16, s -> s.haeltAn = true);
        rund("läuft erst an", 512, 1 << 21, 1 << 16, s -> s.anlauf = 6);
        rund("Kartenleser: erst das dritte Fach ist voll", 512, 1 << 21, 1 << 16, s -> s.faecher = 3);
        rund("kennt den Befehl zum Sichern nicht", 512, 1 << 21, 1 << 16, s -> s.kenntSichernNicht = true);
        rund("verschluckt sich am Befehl zum Sichern", 512, 1 << 21, 1 << 16, s -> s.schluckt = true);
        rund("eine Antwort bleibt aus", 512, 1 << 21, 1 << 16, s -> s.fehlerBei = 9);
        rund("eine Antwort gehört zu einem anderen Befehl", 512, 1 << 21, 1 << 16, s -> s.kaputteAntwort = true);
        rund("meldet einmal Durcheinander", 512, 1 << 21, 1 << 16, s -> s.phase = 10);
        ok(wirft(s -> s.schutz = true, false).equals("SCSI 7/2700"), "Schreibschutz wird gemeldet");
        for (boolean an : new boolean[] {false, true}) ok(wirft(s -> {
            s.defekt = 40;
            s.haeltAn = an;
        }, true).equals("SCSI 3/1100"), "eine defekte Stelle wird gemeldet, nicht verschwiegen" + (an ? " (hält an)" : " (antwortet gleich)"));
        ok(wirft(s -> s.weg = true, true).equals("Der USB-Stick antwortet nicht."), "abgezogen: klarer Satz");
        try {
            Stick s = new Stick(512, 4096);
            s.schutz = true;
            Massenspeicher m = new Massenspeicher(s, 16384);
            m.starten();
            ok(m.nurLesen, "Schreibschutz-Schalter wird erkannt");
            for (long[] x : new long[][] {{-1, 1}, {4096, 1}, {4000, 97}}) try {
                m.lesen(x[0], (int) x[1]);
                ok(false, "außerhalb");
            } catch (IOException e) {
                ok(e.getMessage().startsWith("außerhalb"), "außerhalb des Datenträgers: " + x[0] + " + " + x[1]);
            }
        } catch (IOException e) {
            ok(false, "Schreibschutz: " + e);
        }
        System.out.println(fehler == 0 ? "ALLE OK" : fehler + " FEHLER");
        System.exit(fehler == 0 ? 0 : 1);
    }
}
