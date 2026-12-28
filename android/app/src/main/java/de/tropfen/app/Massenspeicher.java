package de.tropfen.app;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

/**
 * (3.9.7) USB-Stick oder USB-Festplatte ohne Treiber des Systems: Sektoren lesen und schreiben, mit SCSI-Befehlen über „Bulk-Only Transport“ (USB Mass
 * Storage Class 1.0). Android gibt Apps nur Sticks, deren Dateisystem es kennt; einen, den Tropfen am PC ganz verschlüsselt hat, kennt es nicht. Was auf
 * dem Stick liegt, rechnet tropfen/laufwerk aus. Hier steht nur das Protokoll, ohne eine Zeile Android – so lässt es sich auf jedem Rechner prüfen
 * (tests/java/Stick.java). Das Kabel dazu ist UsbPlatte.java.
 */
final class Massenspeicher {
    /** Das Kabel. Werte unter 0: Der Stick hat abgelehnt oder antwortet nicht */
    interface Leitung {
        int hin(byte[] d, int ab, int n, int ms);

        int her(byte[] d, int ab, int n, int ms);

        /** eine angehaltene Richtung wieder freigeben */
        void frei(boolean ein);

        /** „Bulk-Only Mass Storage Reset“: alles vergessen, was gerade lief */
        void neustart();

        int letzteLun();
    }

    /** Der Stick hat den Befehl verstanden und abgelehnt; warum, sagt der „Sense Key“ */
    static final class Abgelehnt extends IOException {
        final int art, genau;

        Abgelehnt(int art, int genau) {
            super("SCSI " + Integer.toHexString(art) + "/" + Integer.toHexString(genau));
            this.art = art;
            this.genau = genau;
        }
    }

    private static final int NICHT_BEREIT = 2, LESEFEHLER = 3, UNBEKANNT = 5, SCHREIBSCHUTZ = 7, KEIN_MEDIUM = 0x3A;
    private static final int KURZ = 5000, LANG = 30000;              // ms: Manche Sticks räumen beim Schreiben sekundenlang auf
    private static final int JE_BEFEHL = 1 << 16;                    // so viel schafft jeder Stick mit einem Befehl

    private final Leitung l;
    private final int stueck;
    private int lun, nr;
    private boolean ohneSichern;
    int bs;
    long sektoren;
    boolean nurLesen;
    String name = "";

    /** stueck: so viele Bytes nimmt das Kabel auf einmal */
    Massenspeicher(Leitung l, int stueck) {
        this.l = l;
        this.stueck = stueck;
    }

    /** Das erste Fach mit einem Datenträger suchen (Kartenleser haben mehrere) und nach Größe und Schreibschutz fragen */
    synchronized void starten() throws IOException {
        IOException warum = null;
        int letzte = Math.max(0, Math.min(15, l.letzteLun()));
        for (lun = 0; lun <= letzte; lun++) {
            try {
                byte[] i = new byte[36];
                befehl(new byte[] {0x12, 0, 0, 0, 36, 0}, i, 0, 36, true, true, 3);
                if ((i[0] & 0x1F) != 0) continue;                    // keine Platte (z. B. das CD-Laufwerk mancher Sticks)
                bereit();
                name = (new String(i, 8, 8, StandardCharsets.US_ASCII).trim() + " " + new String(i, 16, 16, StandardCharsets.US_ASCII).trim()).trim();
                groesse();
                nurLesen = schreibschutz();
                return;
            } catch (IOException e) {
                warum = e;
            }
        }
        throw warum != null ? warum : new IOException("kein Datenträger");
    }

    private void bereit() throws IOException {
        sicher(new byte[6], null, 0, 0, true);                       // Festplatten laufen erst an: bis zu zehn Sekunden warten
    }

    private void groesse() throws IOException {
        byte[] d = new byte[32];
        sicher(new byte[] {0x25, 0, 0, 0, 0, 0, 0, 0, 0, 0}, d, 0, 8, true);
        ByteBuffer b = ByteBuffer.wrap(d);
        long letzter = b.getInt(0) & 0xFFFFFFFFL;
        bs = b.getInt(4);
        if (letzter == 0xFFFFFFFFL) {                                // über 2 TB: dafür gibt es einen eigenen Befehl
            byte[] c = new byte[16];
            c[0] = (byte) 0x9E;
            c[1] = 0x10;
            c[13] = 32;
            sicher(c, d, 0, 32, true);
            letzter = b.getLong(0);
            bs = b.getInt(8);
        }
        sektoren = letzter + 1;
        if (bs < 512 || bs > 65536 || Integer.bitCount(bs) != 1 || sektoren <= 0) throw new IOException("unbrauchbare Größe: " + sektoren + " × " + bs);
    }

    private boolean schreibschutz() {
        byte[] d = new byte[192];
        try {
            return befehl(new byte[] {0x1A, 0, 0x3F, 0, (byte) 192, 0}, d, 0, 192, true, true, 1) >= 3 && (d[2] & 0x80) != 0;
        } catch (IOException e) {
            return false;                                            // kennt nicht jeder Stick
        }
    }

    synchronized byte[] lesen(long ab, int anzahl) throws IOException {
        byte[] d = new byte[pruefen(ab, anzahl)];
        int je = JE_BEFEHL / bs == 0 ? 1 : JE_BEFEHL / bs;
        for (int i = 0; i < anzahl; i += je) {
            int n = Math.min(je, anzahl - i);
            sicher(zugriff(false, ab + i, n), d, i * bs, n * bs, true);
        }
        return d;
    }

    synchronized void schreiben(long ab, byte[] d) throws IOException {
        if (d.length % bs != 0) throw new IOException("keine ganzen Sektoren");
        int anzahl = d.length / bs, je = JE_BEFEHL / bs == 0 ? 1 : JE_BEFEHL / bs;
        pruefen(ab, anzahl);
        for (int i = 0; i < anzahl; i += je) {
            int n = Math.min(je, anzahl - i);
            sicher(zugriff(true, ab + i, n), d, i * bs, n * bs, false);
        }
    }

    /** Was der Stick noch im Zwischenspeicher hat, soll er jetzt wirklich ablegen */
    synchronized void sichern() throws IOException {
        if (ohneSichern) return;
        try {
            befehl(new byte[] {0x35, 0, 0, 0, 0, 0, 0, 0, 0, 0}, null, 0, 0, false, false, 1);
        } catch (Abgelehnt e) {
            if (e.art != UNBEKANNT) throw e;
            ohneSichern = true;                                      // den Befehl kennt er nicht, dann hat er auch keinen Zwischenspeicher
        } catch (IOException e) {
            bereit();                                                // manche verschlucken sich daran, sind sonst aber in Ordnung
            ohneSichern = true;
        }
    }

    private int pruefen(long ab, int anzahl) throws IOException {
        if (ab < 0 || anzahl < 0 || ab + anzahl > sektoren || (long) anzahl * bs > 1 << 28) throw new IOException("außerhalb des Datenträgers");
        return anzahl * bs;
    }

    private static byte[] zugriff(boolean schreiben, long ab, int n) {
        ByteBuffer b;
        if (ab + n > 0xFFFFFFFFL) {
            b = ByteBuffer.allocate(16);
            b.put(0, (byte) (schreiben ? 0x8A : 0x88)).putLong(2, ab).putInt(10, n);
        } else {
            b = ByteBuffer.allocate(10);
            b.put(0, (byte) (schreiben ? 0x2A : 0x28)).putInt(2, (int) ab).putShort(7, (short) n);
        }
        return b.array();
    }

    private void sicher(byte[] cdb, byte[] d, int ab, int n, boolean ein) throws IOException {
        befehl(cdb, d, ab, n, ein, false, 3);
    }

    /**
     * → übertragene Bytes. kurz: Weniger als verlangt ist in Ordnung. stumm: So oft darf die Antwort ausbleiben. Manches Nein ist keins: „Es gibt etwas
     * Neues“ kommt nach jedem Neustart einmal, „noch nicht bereit“ beim Anlaufen einer Festplatte (bis zu zehn Sekunden).
     */
    private int befehl(byte[] cdb, byte[] d, int ab, int n, boolean ein, boolean kurz, int stumm) throws IOException {
        for (int nein = 1; ; ) {
            int r = einmal(cdb, d, ab, n, ein);
            if (r == n || kurz && r >= 0) return r;
            Abgelehnt e = r == -1 ? warum() : null;
            if (e == null) {                                         // keine, eine halbe oder eine unverständliche Antwort
                if (r != -2) neustart();
                if (--stumm <= 0) throw new IOException("Der USB-Stick antwortet nicht.");
                continue;
            }
            if (nein++ > 40 || e.genau >> 8 == KEIN_MEDIUM || e.art == UNBEKANNT || e.art == SCHREIBSCHUTZ || e.art == LESEFEHLER && nein > 3) throw e;
            if (e.art == NICHT_BEREIT) warten(250);
        }
    }

    /** Warum hat er gerade abgelehnt? null: Auch das sagt er nicht */
    private Abgelehnt warum() {
        byte[] s = new byte[18];
        int m = einmal(new byte[] {0x03, 0, 0, 0, 18, 0}, s, 0, 18, true);
        return m < 8 ? null : new Abgelehnt(s[2] & 0x0F, m >= 14 ? (s[12] & 0xFF) << 8 | s[13] & 0xFF : 0);
    }

    /** Ein Durchgang: Befehl, Daten, Antwort. → übertragene Bytes, -1: abgelehnt, -2: durcheinander (und schon neu gestartet) */
    private int einmal(byte[] cdb, byte[] d, int ab, int n, boolean ein) {
        int marke = ++nr, da = 0;
        ByteBuffer b = ByteBuffer.allocate(31).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(0x43425355).putInt(marke).putInt(n).put((byte) (ein && n > 0 ? 0x80 : 0)).put((byte) lun).put((byte) cdb.length).put(cdb);
        if (l.hin(b.array(), 0, 31, KURZ) != 31) {
            neustart();
            return -2;
        }
        while (da < n) {
            int soll = Math.min(n - da, stueck), r = ein ? l.her(d, ab + da, soll, LANG) : l.hin(d, ab + da, soll, LANG);
            if (r < 0) {
                l.frei(ein);                                         // hält an, statt aufzufüllen: Die Antwort kommt trotzdem
                break;
            }
            da += r;
            if (r < soll) break;
        }
        byte[] s = new byte[13];
        int r;
        if (ein && da == 13 && da < n && ByteBuffer.wrap(d, ab, 8).order(ByteOrder.LITTLE_ENDIAN).getLong() == (0x53425355L | (long) marke << 32)) {
            System.arraycopy(d, ab, s, 0, r = 13);                   // manche lassen die Daten weg und antworten gleich
            da = 0;
        } else {
            r = l.her(s, 0, 13, LANG);
            if (r == 0) r = l.her(s, 0, 13, LANG);                   // andere schicken vorher ein leeres Paket
        }
        if (r < 0) {
            l.frei(true);
            r = l.her(s, 0, 13, LANG);
        }
        ByteBuffer a = ByteBuffer.wrap(s).order(ByteOrder.LITTLE_ENDIAN);
        if (r != 13 || a.getInt(0) != 0x53425355 || a.getInt(4) != marke || s[12] < 0 || s[12] > 1) {
            neustart();
            return -2;
        }
        return s[12] == 1 ? -1 : da;
    }

    private void neustart() {
        l.neustart();
        l.frei(true);
        l.frei(false);
    }

    private static void warten(int ms) {
        try {
            if (ms > 0) Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
