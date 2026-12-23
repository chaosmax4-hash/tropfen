package de.tropfen.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;

/**
 * Vordergrund-Dienst während Live-Funk/Direktverbindung: Android erlaubt Mikrofon und Wiedergabe sonst nur, solange
 * die App sichtbar ist (Android 17: auch die Wiedergabe). Der Dienst selbst tut nichts – er hält Tropfen
 * „im Vordergrund“; die eigentliche Arbeit macht Python im selben Prozess.
 */
public class LiveService extends Service {
    static final String CHANNEL = "live";
    static boolean running = false;

    static void start(Context c) {
        try {
            Intent i = new Intent(c, LiveService.class);
            if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i);
            else c.startService(i);
        } catch (Exception e) {
            Log.w("Tropfen", "Live-Dienst nicht gestartet", e);
        }
    }

    static void stop(Context c) {
        try {
            c.stopService(new Intent(c, LiveService.class));
        } catch (Exception e) {
            Log.w("Tropfen", "Live-Dienst", e);
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public int onStartCommand(Intent intent, int flags, int startId) {
        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            if (nm != null) {
                nm.createNotificationChannel(new NotificationChannel(CHANNEL, MainActivity.text("Live-Funk"),
                        NotificationManager.IMPORTANCE_LOW));
            }
            b = new Notification.Builder(this, CHANNEL);
        } else {
            b = new Notification.Builder(this);
        }
        Intent open = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(this, 0, open,
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        b.setContentTitle("Tropfen – " + MainActivity.text("Live-Funk"))
                .setContentText(MainActivity.text("Empfang und Senden laufen"))
                .setSmallIcon(R.drawable.ic_stat)
                .setOngoing(true)
                .setContentIntent(pi);
        Notification n = b.build();
        try {
            if (Build.VERSION.SDK_INT >= 30) {
                startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                        | ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            } else if (Build.VERSION.SDK_INT >= 29) {
                startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
            } else {
                startForeground(1, n);
            }
            running = true;
        } catch (Exception e) {
            Log.w("Tropfen", "Vordergrund-Dienst abgelehnt", e);
            stopSelf();
        }
        return START_NOT_STICKY;
    }

    @Override
    public void onDestroy() {
        running = false;
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
