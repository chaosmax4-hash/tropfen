package de.tropfen.app;

import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.hardware.usb.UsbConstants;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import android.os.Build;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * Sendetaste (PTT) über die Steuerleitungen RTS/DTR eines USB-Seriell-Adapters – wie am PC mit pyserial.
 * Unterstützt CP210x (z. B. Digirig), FTDI, CH34x, PL2303 und CDC-ACM. Es werden nur Steuerbefehle gesendet.
 */
public final class UsbPtt {
    static final String ACTION = "de.tropfen.app.USB_PERMISSION";

    private static final class Handle {
        UsbDeviceConnection conn;
        UsbInterface iface;
        int index;
        String kind;
        int port;
    }

    private static final HashMap<Integer, Handle> HANDLES = new HashMap<>();
    private static int nextId = 1;

    private UsbPtt() {
    }

    static String kind(UsbDevice d) {
        int vid = d.getVendorId();
        if (vid == 0x10C4) return "cp210x";
        if (vid == 0x0403) return "ftdi";
        if (vid == 0x1A86) return "ch34x";
        if (vid == 0x067B) return "pl2303";
        for (int i = 0; i < d.getInterfaceCount(); i++) {
            int c = d.getInterface(i).getInterfaceClass();
            if (c == UsbConstants.USB_CLASS_COMM) return "cdc";
        }
        return null;
    }

    /** Liste für die Auswahl: „Gerätename|Beschriftung“. */
    public static String[] list(Context c) {
        UsbManager m = (UsbManager) c.getSystemService(Context.USB_SERVICE);
        ArrayList<String> out = new ArrayList<>();
        if (m == null) return new String[0];
        for (UsbDevice d : m.getDeviceList().values()) {
            String k = kind(d);
            if (k == null) continue;
            String name = d.getProductName();
            if (name == null || name.trim().isEmpty()) name = d.getManufacturerName();
            if (name == null || name.trim().isEmpty()) name = "USB-Seriell";
            out.add(d.getDeviceName() + "|" + name.trim() + " (" + k + ", "
                    + String.format(Locale.ROOT, "%04x:%04x", d.getVendorId(), d.getProductId()) + ")");
        }
        return out.toArray(new String[0]);
    }

    private static boolean askPermission(Context c, UsbManager m, UsbDevice d, long timeoutMs) throws Exception {
        if (m.hasPermission(d)) return true;
        final CountDownLatch done = new CountDownLatch(1);
        BroadcastReceiver r = new BroadcastReceiver() {
            @Override
            public void onReceive(Context ctx, Intent i) {
                done.countDown();
            }
        };
        IntentFilter f = new IntentFilter(ACTION);
        if (Build.VERSION.SDK_INT >= 33) c.registerReceiver(r, f, Context.RECEIVER_NOT_EXPORTED);
        else c.registerReceiver(r, f);
        try {
            int flags = Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0;
            PendingIntent pi = PendingIntent.getBroadcast(c, 0, new Intent(ACTION).setPackage(c.getPackageName()), flags);
            m.requestPermission(d, pi);
            done.await(timeoutMs, TimeUnit.MILLISECONDS);
        } finally {
            try {
                c.unregisterReceiver(r);
            } catch (Exception ignored) {
            }
        }
        return m.hasPermission(d);
    }

    /** Öffnet den Adapter (fragt einmal nach der USB-Erlaubnis). Rückgabe: Kennung für setLines/close. */
    public static synchronized int open(Context c, String deviceName, int timeoutMs) throws Exception {
        UsbManager m = (UsbManager) c.getSystemService(Context.USB_SERVICE);
        if (m == null) throw new Exception("USB wird von diesem Gerät nicht unterstützt");
        UsbDevice d = m.getDeviceList().get(deviceName);
        if (d == null) throw new Exception("USB-Adapter nicht gefunden – eingesteckt? („Geräte neu einlesen“)");
        String k = kind(d);
        if (k == null) throw new Exception("kein unterstützter USB-Seriell-Adapter");
        if (!askPermission(c, m, d, timeoutMs)) throw new Exception("USB-Zugriff nicht erlaubt");
        UsbDeviceConnection conn = m.openDevice(d);
        if (conn == null) throw new Exception("USB-Adapter ließ sich nicht öffnen");
        int idx = 0;
        if (k.equals("cdc")) {
            for (int i = 0; i < d.getInterfaceCount(); i++) {
                if (d.getInterface(i).getInterfaceClass() == UsbConstants.USB_CLASS_COMM) {
                    idx = i;
                    break;
                }
            }
        }
        UsbInterface ui = d.getInterface(idx);
        conn.claimInterface(ui, true);
        Handle h = new Handle();
        h.conn = conn;
        h.iface = ui;
        h.index = ui.getId();
        h.kind = k;
        h.port = d.getInterfaceCount() > 1 ? idx + 1 : 0;
        if (k.equals("cp210x")) conn.controlTransfer(0x41, 0x00, 0x0001, h.index, null, 0, 1000);   // IFC_ENABLE
        if (k.equals("ch34x")) conn.controlTransfer(0x40, 0xA1, 0, 0, null, 0, 1000);               // Grundeinstellung
        int id = nextId++;
        HANDLES.put(id, h);
        return id;
    }

    /** Steuerleitungen setzen (true = aktiv). */
    public static synchronized void setLines(int id, boolean dtr, boolean rts) throws Exception {
        Handle h = HANDLES.get(id);
        if (h == null) throw new Exception("USB-Adapter ist nicht geöffnet");
        int r;
        switch (h.kind) {
            case "cp210x":
                r = h.conn.controlTransfer(0x41, 0x07, (dtr ? 1 : 0) | (rts ? 2 : 0) | 0x0300, h.index, null, 0, 1000);
                break;
            case "ftdi": {
                int a = h.conn.controlTransfer(0x40, 0x01, dtr ? 0x0101 : 0x0100, h.port, null, 0, 1000);
                int b = h.conn.controlTransfer(0x40, 0x01, rts ? 0x0202 : 0x0200, h.port, null, 0, 1000);
                r = Math.min(a, b);
                break;
            }
            case "ch34x": {
                int bits = (dtr ? 0x20 : 0) | (rts ? 0x40 : 0);
                r = h.conn.controlTransfer(0x40, 0xA4, ~bits & 0xFF, 0, null, 0, 1000);
                break;
            }
            default:   // CDC-ACM und PL2303: SET_CONTROL_LINE_STATE
                r = h.conn.controlTransfer(0x21, 0x22, (dtr ? 1 : 0) | (rts ? 2 : 0), h.index, null, 0, 1000);
        }
        if (r < 0) throw new Exception("USB: Sendetaste ließ sich nicht schalten (" + h.kind + ")");
    }

    public static synchronized void close(int id) {
        Handle h = HANDLES.remove(id);
        if (h == null) return;
        try {
            h.conn.releaseInterface(h.iface);
        } catch (Exception ignored) {
        }
        h.conn.close();
    }
}
