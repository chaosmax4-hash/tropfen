package de.tropfen.app;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.util.Log;

import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * (3.9.4) Selbst-Update: installiert eine schon geladene und gegen SHA256SUMS geprüfte APK (gleicher Tropfen-Schlüssel –
 * Android prüft die Signatur selbst und lehnt fremde APKs ab). Über eine PackageInstaller-Sitzung: ab Android 12 ohne
 * Rückfrage, sobald Tropfen sich einmal selbst installiert hat; beim ersten Mal fragt Android einmal nach
 * („Unbekannte Apps installieren“ für Tropfen erlauben und „Aktualisieren“ tippen).
 */
public final class SelfUpdate extends BroadcastReceiver {
    private static final String TAG = "TropfenUpdate";

    /** true = Installation gestartet; false = erst die Erlaubnis „Unbekannte Apps installieren“ nötig (Einstellungen offen). */
    static boolean install(final Activity a, final String path) {
        final File f = new File(path);
        if (!f.isFile()) return false;
        if (Build.VERSION.SDK_INT >= 26 && !a.getPackageManager().canRequestPackageInstalls()) {
            a.runOnUiThread(() -> {
                try {
                    a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + a.getPackageName())));
                } catch (Exception e) { Log.w(TAG, "Einstellungen", e); }
            });
            return false;
        }
        new Thread(() -> {
            try {
                PackageInstaller pi = a.getPackageManager().getPackageInstaller();
                PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                p.setAppPackageName(a.getPackageName());
                p.setSize(f.length());
                if (Build.VERSION.SDK_INT >= 31) p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
                if (Build.VERSION.SDK_INT >= 34) p.setRequestUpdateOwnership(true);
                int id = pi.createSession(p);
                try (PackageInstaller.Session s = pi.openSession(id)) {
                    try (InputStream in = new FileInputStream(f); OutputStream out = s.openWrite("tropfen.apk", 0, f.length())) {
                        byte[] buf = new byte[1 << 16];
                        int n;
                        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                        s.fsync(out);
                    }
                    int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                    PendingIntent pend = PendingIntent.getBroadcast(a, id, new Intent(a, SelfUpdate.class).setPackage(a.getPackageName()), flags);
                    s.commit(pend.getIntentSender());
                }
            } catch (Exception e) {
                Log.e(TAG, "Installation", e);
            }
        }, "tropfen-update").start();
        return true;
    }

    @SuppressWarnings("deprecation")
    private static Intent legacyIntent(Intent it) {
        return (Intent) it.getParcelableExtra(Intent.EXTRA_INTENT);
    }

    @Override
    public void onReceive(Context c, Intent it) {
        int status = it.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {         // erstes Mal: Android fragt einmal nach
            Intent confirm;
            if (Build.VERSION.SDK_INT >= 33) confirm = it.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class);
            else confirm = legacyIntent(it);
            if (confirm != null) {
                confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                try { c.startActivity(confirm); } catch (Exception e) { Log.w(TAG, "Bestätigung", e); }
            }
        } else if (status != PackageInstaller.STATUS_SUCCESS) {
            Log.w(TAG, "Update nicht installiert: " + it.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
        }
    }
}
