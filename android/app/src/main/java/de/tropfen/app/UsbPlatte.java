package de.tropfen.app;

import android.content.Context;
import android.hardware.usb.UsbConstants;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbEndpoint;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import android.os.Build;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;

/**
 * (3.9.7) Ein USB-Stick oder eine USB-Festplatte am Handy, Sektor für Sektor – für Laufwerke, die Tropfen am PC ganz verschlüsselt hat. Android fragt vorher,
 * ob Tropfen auf das Gerät zugreifen darf. Das Protokoll steht in Massenspeicher.java, aufgerufen wird das hier von tropfen_android/usbplatte.py.
 */
public final class UsbPlatte {
    private static final HashMap<Integer, UsbPlatte> OFFEN = new HashMap<>();
    private static int naechste = 1;

    private final UsbManager usb;
    private final String geraet;
    private final UsbDeviceConnection c;
    private final UsbInterface i;
    private final Massenspeicher m;

    private UsbPlatte(UsbManager usb, UsbDevice d, UsbDeviceConnection c, final UsbInterface i) throws IOException {
        this.usb = usb;
        this.c = c;
        this.i = i;
        geraet = d.getDeviceName();
        UsbEndpoint e = null, a = null;
        for (int n = 0; n < i.getEndpointCount(); n++) {
            UsbEndpoint p = i.getEndpoint(n);
            if (p.getType() != UsbConstants.USB_ENDPOINT_XFER_BULK) continue;
            if (p.getDirection() == UsbConstants.USB_DIR_IN) e = p;
            else a = p;
        }
        final UsbEndpoint ein = e, aus = a;
        if (ein == null || aus == null) throw new IOException("kein Speicher");
        m = new Massenspeicher(new Massenspeicher.Leitung() {
            @Override
            public int hin(byte[] b, int ab, int n, int ms) {
                return c.bulkTransfer(aus, b, ab, n, ms);
            }

            @Override
            public int her(byte[] b, int ab, int n, int ms) {
                return c.bulkTransfer(ein, b, ab, n, ms);
            }

            @Override
            public void frei(boolean rein) {                         // CLEAR_FEATURE(ENDPOINT_HALT)
                c.controlTransfer(0x02, 0x01, 0, (rein ? ein : aus).getAddress(), null, 0, 1000);
            }

            @Override
            public void neustart() {
                c.controlTransfer(0x21, 0xFF, 0, i.getId(), null, 0, 1000);
                c.setInterface(i);                                   // beide Seiten zählen die Pakete wieder von vorn
            }

            @Override
            public int letzteLun() {
                byte[] b = new byte[1];
                return c.controlTransfer(0xA1, 0xFE, 0, i.getId(), b, 1, 1000) == 1 ? b[0] : 0;
            }
        }, Build.VERSION.SDK_INT >= 28 ? 1 << 16 : 1 << 14);          // vor Android 9 höchstens 16 KB auf einmal
    }

    /** Die Seite des Geräts, die Speicher ist und „Bulk-Only“ spricht (schnelle Gehäuse bieten daneben noch UAS an) */
    private static UsbInterface speicher(UsbDevice d) {
        for (int n = 0; n < d.getInterfaceCount(); n++) {
            UsbInterface i = d.getInterface(n);
            if (i.getInterfaceClass() == UsbConstants.USB_CLASS_MASS_STORAGE && i.getInterfaceProtocol() == 0x50) return i;
        }
        return null;
    }

    /** Für die Auswahl: „Gerätename|Beschriftung“ */
    public static String[] liste(Context ctx) {
        UsbManager m = (UsbManager) ctx.getSystemService(Context.USB_SERVICE);
        ArrayList<String> aus = new ArrayList<>();
        if (m != null) for (UsbDevice d : m.getDeviceList().values()) {
            if (speicher(d) == null) continue;
            String h = d.getManufacturerName(), p = d.getProductName();
            String name = ((h == null ? "" : h.trim()) + " " + (p == null ? "" : p.trim())).trim();
            aus.add(d.getDeviceName() + "|" + name);
        }
        return aus.toArray(new String[0]);
    }

    /** Öffnen; Android fragt dabei nach der Erlaubnis. → Kennung für alles Weitere, 0: nicht erlaubt. Nicht im Oberflächen-Faden aufrufen */
    public static int oeffnen(Context ctx, String geraet, int ms) throws Exception {
        UsbManager m = (UsbManager) ctx.getSystemService(Context.USB_SERVICE);
        UsbDevice d = m == null ? null : m.getDeviceList().get(geraet);
        UsbInterface i = d == null ? null : speicher(d);
        if (i == null) throw new IOException("Der USB-Stick ist nicht mehr da.");
        if (!UsbPtt.askPermission(ctx, m, d, ms)) return 0;
        UsbDeviceConnection c = m.openDevice(d);
        if (c == null) throw new IOException("Der USB-Stick lässt sich nicht öffnen.");
        try {
            if (!c.claimInterface(i, true)) throw new IOException("Der USB-Stick lässt sich nicht öffnen.");      // true: Android gibt ihn dafür her
            for (int n = 0; n < d.getInterfaceCount(); n++) if (d.getInterface(n) != i && d.getInterface(n).getId() == i.getId()) {
                c.setInterface(i);                                   // Android sprach vielleicht schon UAS mit ihm
                break;
            }
            UsbPlatte p = new UsbPlatte(m, d, c, i);
            p.m.starten();
            synchronized (OFFEN) {
                OFFEN.put(naechste, p);
                return naechste++;
            }
        } catch (Exception e) {
            c.close();
            throw e;
        }
    }

    private static UsbPlatte von(int nr) throws IOException {
        synchronized (OFFEN) {
            UsbPlatte p = OFFEN.get(nr);
            if (p == null) throw new IOException("Der USB-Stick ist schon geschlossen.");
            return p;
        }
    }

    interface Tun<T> { T tun(Massenspeicher m) throws IOException; }

    private static <T> T mit(int nr, Tun<T> t) throws IOException {
        UsbPlatte p = von(nr);
        try {
            return t.tun(p.m);
        } catch (IOException e) {
            if (!p.usb.getDeviceList().containsKey(p.geraet)) throw new IOException("Der USB-Stick ist nicht mehr da.");
            throw e;
        }
    }

    /** {Sektorgröße, Sektoren, 1 = schreibgeschützt} */
    public static long[] masse(int nr) throws IOException {
        Massenspeicher m = von(nr).m;
        return new long[] {m.bs, m.sektoren, m.nurLesen ? 1 : 0};
    }

    public static byte[] lesen(int nr, long ab, int anzahl) throws IOException {
        return mit(nr, m -> m.lesen(ab, anzahl));
    }

    public static void schreiben(int nr, long ab, byte[] d) throws IOException {
        mit(nr, m -> {
            m.schreiben(ab, d);
            return null;
        });
    }

    public static void sichern(int nr) throws IOException {
        mit(nr, m -> {
            m.sichern();
            return null;
        });
    }

    public static void schliessen(int nr) {
        UsbPlatte p;
        synchronized (OFFEN) {
            p = OFFEN.remove(nr);
        }
        if (p == null) return;
        try {
            p.c.releaseInterface(p.i);
        } finally {
            p.c.close();
        }
    }
}
