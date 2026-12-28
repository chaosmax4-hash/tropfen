package de.tropfen.app;

import android.annotation.TargetApi;
import android.app.Activity;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.os.Build;
import android.os.CancellationSignal;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import javax.crypto.Cipher;

/**
 * Fingerabdruck oder Gesicht (Klasse 3) für die gespeicherten Schlüsselbunde (tropfen/data/tresor.py, Schloss „finger“). Der Schlüssel liegt im
 * Android Keystore und gibt nur nach einer erfolgreichen Prüfung EINE Rechnung frei: Die Chiffre hängt fest an der Anfrage (CryptoObject). Ein
 * Programm, das nur „Finger war richtig“ vorspielt, bekommt nichts. Ab Android 11.
 */
public final class Finger {
    private static volatile String grund = "";

    private Finger() { }

    /** Ist auf diesem Handy ein Finger oder Gesicht eingerichtet, das dafür sicher genug ist? */
    public static boolean geht(Activity a) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || a == null) return false;
        BiometricManager m = a.getSystemService(BiometricManager.class);
        return m != null && m.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) == BiometricManager.BIOMETRIC_SUCCESS;
    }

    /** Warum rechnen() nichts zurückgab (Text vom System, in der Sprache des Handys) */
    public static String grund() { return grund; }

    /** Zeigt das Fenster des Systems und rechnet danach chiffre.doFinal(daten). Wartet im aufrufenden Faden (nie der Oberflächen-Faden!); null = nicht geklappt. */
    @TargetApi(Build.VERSION_CODES.R)
    public static byte[] rechnen(Activity a, Cipher chiffre, byte[] daten, String titel, String text, String abbrechen) {
        grund = "";
        if (a == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return null;
        CountDownLatch fertig = new CountDownLatch(1);
        CancellationSignal halt = new CancellationSignal();
        byte[][] aus = {null};
        a.runOnUiThread(() -> {
            try {
                BiometricPrompt p = new BiometricPrompt.Builder(a).setTitle(titel).setSubtitle(text)
                        .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
                        .setNegativeButton(abbrechen, a.getMainExecutor(), (d, w) -> fertig.countDown()).build();
                p.authenticate(new BiometricPrompt.CryptoObject(chiffre), halt, a.getMainExecutor(), new BiometricPrompt.AuthenticationCallback() {
                    @Override
                    public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                        try {
                            aus[0] = r.getCryptoObject().getCipher().doFinal(daten);
                        } catch (Exception e) {
                            grund = String.valueOf(e.getMessage());
                        }
                        fertig.countDown();
                    }

                    @Override
                    public void onAuthenticationError(int nummer, CharSequence was) {          // abgebrochen, zu oft falsch, gesperrt …
                        grund = String.valueOf(was);
                        fertig.countDown();
                    }
                });
            } catch (Exception e) {
                grund = String.valueOf(e.getMessage());
                fertig.countDown();
            }
        });
        try {
            if (!fertig.await(2, TimeUnit.MINUTES)) halt.cancel();
        } catch (InterruptedException e) {
            halt.cancel();
            Thread.currentThread().interrupt();
        }
        return aus[0];
    }
}
