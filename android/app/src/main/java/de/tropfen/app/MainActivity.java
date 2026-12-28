package de.tropfen.app;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.PersistableBundle;
import android.os.SystemClock;
import android.provider.Settings;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.window.OnBackInvokedDispatcher;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/**
 * Tropfen für Android: eine WebView zeigt die Oberfläche (assets/web), Python (Chaquopy) führt die
 * unveränderte Tropfen-Oberfläche aus (tropfen_android.main). Diese Klasse liefert nur die Android-Dienste:
 * Brücke WebView <-> Python, Berechtigungen, Zwischenablage, Öffnen/Teilen, Zurück-Taste, Bildschirmränder.
 */
public class MainActivity extends Activity {
    static final String TAG = "Tropfen";
    static final int REQ_STORAGE = 12;

    private WebView web;
    private View topBar, bottomBar, wurzel;
    private PyObject pyMain;
    private final Handler ui = new Handler(Looper.getMainLooper());
    /** WebView -> Python in EINEM eigenen Faden: die WebView wartet nie auf Python, die Reihenfolge bleibt. */
    private final ExecutorService toPython = Executors.newSingleThreadExecutor();

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        wurzel = root;
        topBar = new View(this);
        bottomBar = new View(this);
        web = new WebView(this);
        root.addView(topBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        root.addView(web, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(bottomBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        setContentView(root);
        setupBars();
        // Farben vom letzten Mal, damit beim Start nichts aufblitzt – außer das Handy hat inzwischen zwischen Hell und Dunkel gewechselt
        SharedPreferences p = getSharedPreferences("aussehen", MODE_PRIVATE);
        boolean nacht = nacht(), gilt = p.contains("farbe") && p.getBoolean("nacht", nacht) == nacht;
        faerben(gilt ? p.getInt("farbe", 0) : getColor(R.color.tropfen_bg), gilt ? p.getBoolean("dunkel", nacht) : nacht);
        setupInsets(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);          // file:///android_asset bleibt erlaubt
        s.setAllowContentAccess(false);
        s.setTextZoom(100);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        web.addJavascriptInterface(new Bridge(), "TkBridge");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return true;                                  // keine Navigation weg von der Oberfläche
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                systemMelden();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage m) {
                Log.i("TropfenJS", m.message() + " (" + m.sourceId() + ":" + m.lineNumber() + ")");
                return true;
            }
        });
        web.loadUrl("file:///android_asset/web/index.html");
        setupBack();
        startPython();
        deliverShare(getIntent());
    }

    // ------------------------------------------------------------------ Python
    /** Python starten, falls es noch nicht läuft (auch für ImText.java, das ohne dieses Fenster auskommt) */
    static synchronized PyObject python(Context c) {
        if (!Python.isStarted()) {
            if (!android.os.Process.is64Bit()) {                      // Argon2 in Stücken (tropfen/core/argonteile.py) gibt es nur in der 32-Bit-App
                try { System.loadLibrary("tropfenargon"); } catch (UnsatisfiedLinkError e) { Log.w(TAG, "libtropfenargon.so fehlt", e); }
            }
            Python.start(new AndroidPlatform(c.getApplicationContext()));
        }
        return Python.getInstance().getModule("tropfen_android.main");
    }

    private void startPython() {
        try {
            pyMain = python(this);
            JSONObject a = buildArgs(this);
            Intent it = getIntent();
            a.put("selftest", it != null && it.getBooleanExtra("selftest", false));
            if (it != null && it.getStringExtra("view") != null) a.put("view", it.getStringExtra("view"));
            pyMain.callAttr("start", this, a.toString());
        } catch (Throwable t) {
            Log.e(TAG, "Python-Start fehlgeschlagen", t);
            final String text = Log.getStackTraceString(t);
            ui.postDelayed(() -> showFatal(text), 800);
        }
    }

    static JSONObject buildArgs(Context c) throws Exception {
        JSONObject a = new JSONObject();
        a.put("storage", Environment.getExternalStorageDirectory().getAbsolutePath());
        a.put("download", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).getAbsolutePath());
        a.put("documents", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS).getAbsolutePath());
        File app = c.getExternalFilesDir(null);
        a.put("appfiles", app != null ? app.getAbsolutePath() : c.getFilesDir().getAbsolutePath());
        a.put("files", c.getFilesDir().getAbsolutePath());
        a.put("cache", c.getCacheDir().getAbsolutePath());
        JSONArray vols = new JSONArray();
        File[] dirs = c.getExternalFilesDirs(null);
        for (int i = 1; i < dirs.length; i++) {
            if (dirs[i] == null) continue;
            String p = dirs[i].getAbsolutePath();
            int k = p.indexOf("/Android/data/");
            if (k > 0) vols.put(new JSONArray().put(i == 1 ? "SD-Karte" : "SD-Karte " + i).put(p.substring(0, k)));   // (übersetzt wird beim Anzeigen)
        }
        a.put("volumes", vols);
        a.put("sdk", Build.VERSION.SDK_INT);
        a.put("model", Build.MANUFACTURER + " " + Build.MODEL);
        return a;
    }

    /** Python -> WebView (aus beliebigem Faden). */
    public void toJs(final String json) {
        ui.post(() -> {
            if (web != null) web.evaluateJavascript("window.tkRecv && tkRecv(" + JSONObject.quote(json) + ")", null);      // ist die Seite noch nicht da, meldet sie sich selbst
        });
    }

    public void fatal(final String text) {
        ui.post(() -> showFatal(text));
    }

    private void showFatal(String text) {
        if (web != null) web.evaluateJavascript("window.tkFatal && tkFatal(" + JSONObject.quote(text) + ")", null);
    }

    /** Die Oberfläche wurde beendet (Hauptfenster geschlossen). */
    public void pythonFinished() {
        ui.post(() -> {
            LiveService.stop(this);
            finishAndRemoveTask();
        });
    }

    final class Bridge {
        @JavascriptInterface
        public void post(final String msg) {
            toPython.execute(() -> {
                PyObject m = pyMain;
                if (m == null) return;
                try {
                    m.callAttr("on_message", msg);
                } catch (Throwable t) {
                    Log.e(TAG, "Brücke", t);
                }
            });
        }

        /** Die Seite hat ihr Aussehen gewählt: Statusleiste und Navigationsleiste in derselben Farbe, Symbole passend hell oder dunkel. */
        /** Nur für das Startbild auf sehr alten Geräten (index.html): „Android System WebView“ oder Chrome im Laden öffnen. */
        @JavascriptInterface
        public void anzeigeAktualisieren() {
            ui.post(() -> {
                String p = "com.android.chrome";                      // bis Android 9 zeichnet Chrome die Seiten
                if (Build.VERSION.SDK_INT >= 26 && WebView.getCurrentWebViewPackage() != null) p = WebView.getCurrentWebViewPackage().packageName;
                for (String u : new String[] {"market://details?id=" + p, "https://play.google.com/store/apps/details?id=" + p}) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(u))); return; } catch (RuntimeException e) { Log.i(TAG, "kein Laden: " + e); }
                }
            });
        }

        @JavascriptInterface
        public void leisten(final String farbe, final boolean dunkel) {
            final int f;
            try {
                f = Color.parseColor(farbe.trim()) | 0xFF000000;
            } catch (RuntimeException e) {
                return;                                       // keine Farbe, die Android kennt – so lassen, wie es ist
            }
            ui.post(() -> {
                faerben(f, dunkel);
                getSharedPreferences("aussehen", MODE_PRIVATE).edit().putInt("farbe", f).putBoolean("dunkel", dunkel).putBoolean("nacht", nacht()).apply();
            });
        }
    }

    // ------------------------------------------------------------------ Hell und dunkel
    private boolean nacht() {
        return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
    }

    /** Nachtmodus (gilt, wenn in Tropfen „Wie das System“ steht) und Schriftgröße aus den Einstellungen des Handys an die Seite melden. */
    private void systemMelden() {
        if (web != null) web.evaluateJavascript("window.tkSystemDunkel && (tkSystemDunkel(" + nacht() + "), tkSystemSchrift("
                + getResources().getConfiguration().fontScale + "))", null);
    }

    @Override
    public void onConfigurationChanged(Configuration neu) {
        super.onConfigurationChanged(neu);
        systemMelden();
    }

    // ------------------------------------------------------------------ Texte in der Sprache der App (für Meldungen von Android)
    private static final Map<String, String> TEXTE = new ConcurrentHashMap<>();

    /** Deutscher Text -> Sprache, die in Tropfen gewählt ist (Python schickt die Liste beim Start und beim Wechsel). */
    static String text(String deutsch) {
        String s = TEXTE.get(deutsch);
        return s != null ? s : deutsch;
    }

    public void texte(String json) {
        try {
            JSONObject j = new JSONObject(json);
            for (Iterator<String> it = j.keys(); it.hasNext(); ) {
                String k = it.next();
                TEXTE.put(k, j.getString(k));
            }
        } catch (Exception e) {
            Log.w(TAG, "Texte", e);
        }
    }

    // ------------------------------------------------------------------ Zwischenablage
    public void setClipboard(final String text) {
        ui.post(() -> {
            geheim = null;
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Tropfen", text));
        });
    }

    private String geheim;                       // was Tropfen zuletzt Geheimes hineingelegt hat und wieder löschen soll
    private long geheimBis;
    private final Runnable geheimWeg = this::geheimPruefen;

    /** Klartext oder Schlüssel (gui/ablage.py): keine Vorschau, kein Verlauf der Tastatur. Nach den Sekunden verschwindet er wieder, aber nur, wenn
     *  noch dasselbe darin steht. Nachsehen darf eine App nur, solange sie vorn ist – sonst geschieht es beim Zurückkommen (onWindowFocusChanged). */
    public void setClipboardGeheim(final String text, final int sekunden) {
        ui.post(() -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm == null) return;
            ClipData c = ClipData.newPlainText("Tropfen", text);
            if (Build.VERSION.SDK_INT >= 24) {
                PersistableBundle x = new PersistableBundle();
                x.putBoolean("android.content.extra.IS_SENSITIVE", true);
                c.getDescription().setExtras(x);
            }
            cm.setPrimaryClip(c);
            ui.removeCallbacks(geheimWeg);
            geheim = text;
            geheimBis = sekunden > 0 ? SystemClock.elapsedRealtime() + sekunden * 1000L : Long.MAX_VALUE;
            if (sekunden > 0) ui.postDelayed(geheimWeg, sekunden * 1000L);
        });
    }

    /** Geheimes jetzt löschen (Tropfen wird gesperrt oder beendet). */
    public void leereClipboard() {
        ui.post(() -> {
            geheimBis = 0;
            geheimPruefen();
        });
    }

    private void geheimPruefen() {
        if (geheim == null || SystemClock.elapsedRealtime() < geheimBis) return;
        if (Build.VERSION.SDK_INT >= 29 && !hasWindowFocus()) return;
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null && cm.hasPrimaryClip()) {
            ClipData c = cm.getPrimaryClip();
            CharSequence t = c != null && c.getItemCount() > 0 ? c.getItemAt(0).getText() : null;
            if (t != null && geheim.contentEquals(t)) {
                if (Build.VERSION.SDK_INT >= 28) cm.clearPrimaryClip();
                else cm.setPrimaryClip(ClipData.newPlainText("", ""));
            }
        }
        geheim = null;
    }

    @Override
    public void onWindowFocusChanged(boolean hat) {
        super.onWindowFocusChanged(hat);
        if (hat) ui.postDelayed(geheimWeg, 300);        // gleich nach dem Zurückkommen antwortet Android manchmal noch „leer“
    }

    public String getClipboard() {
        FutureTask<String> f = new FutureTask<>(() -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm == null || !cm.hasPrimaryClip()) return "";
            ClipData c = cm.getPrimaryClip();
            if (c == null || c.getItemCount() == 0) return "";
            CharSequence t = c.getItemAt(0).coerceToText(this);
            return t == null ? "" : t.toString();
        });
        ui.post(f);
        try {
            return f.get(2, TimeUnit.SECONDS);
        } catch (Exception e) {
            return "";
        }
    }

    // ------------------------------------------------------------------ Berechtigungen
    public boolean hasPermission(String p) {
        return checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED;
    }

    public void requestPermission(final String p, final int code) {
        ui.post(() -> requestPermissions(new String[]{p}, code));
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        super.onRequestPermissionsResult(code, perms, results);
        boolean ok = results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED;
        PyObject m = pyMain;
        if (m != null) {
            try {
                m.callAttr("on_permission", perms.length > 0 ? perms[0] : "", ok);
            } catch (Throwable t) {
                Log.e(TAG, "Berechtigung", t);
            }
        }
    }

    public boolean hasAllFilesAccess() {
        if (Build.VERSION.SDK_INT >= 30) return Environment.isExternalStorageManager();
        return hasPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE);
    }

    /** (3.9.7) Für die Sicherheits-Übersicht: {Speicher verschlüsselt?, Bildschirmsperre eingerichtet?} */
    public boolean[] speicherSchutz() {
        int z = ((android.app.admin.DevicePolicyManager) getSystemService(Context.DEVICE_POLICY_SERVICE)).getStorageEncryptionStatus();
        boolean an = z == android.app.admin.DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE || z == android.app.admin.DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE_DEFAULT_KEY
                || z == android.app.admin.DevicePolicyManager.ENCRYPTION_STATUS_ACTIVE_PER_USER;
        return new boolean[]{an, ((android.app.KeyguardManager) getSystemService(Context.KEYGUARD_SERVICE)).isDeviceSecure()};
    }

    /** Kachel „Tropfen sperren“ (SperrKachel.java) oder „Kopierter Text“ (TextKachel.java) anbieten */
    public void kachelAnbieten(final boolean text) {
        runOnUiThread(() -> { try { SperrKachel.anbieten(this, text); } catch (Exception e) { Log.w(TAG, "Kachel", e); } });
    }

    /** Einstellungen des Handys: Sicherheit (Bildschirmsperre) */
    public void sicherheitOeffnen() {
        runOnUiThread(() -> { try { startActivity(new Intent(Settings.ACTION_SECURITY_SETTINGS)); } catch (Exception e) { Log.w(TAG, "Sicherheit", e); } });
    }

    public void requestAllFilesAccess() {
        ui.post(() -> {
            if (Build.VERSION.SDK_INT >= 30) {
                try {
                    startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                            Uri.parse("package:" + getPackageName())));
                } catch (Exception e) {
                    try {
                        startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
                    } catch (Exception e2) {
                        Log.e(TAG, "Einstellungen", e2);
                    }
                }
            } else {
                requestPermissions(new String[]{Manifest.permission.READ_EXTERNAL_STORAGE,
                        Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQ_STORAGE);
            }
        });
    }

    /** Fenster mit Schlüsseln (gui/wache.py): Bildschirmfotos, Aufnahmen und die Übersicht der offenen Apps zeigen Tropfen dann nicht. */
    public void setSecure(final boolean an) {
        ui.post(() -> {
            if (an) getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
            else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        });
    }

    // ------------------------------------------------------------------ Live-Funk, Dateien
    public void keepScreenOn(final boolean on) {
        ui.post(() -> {
            if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        });
    }

    /** Vordergrund-Dienst während Live-Funk (Mikrofon/Wiedergabe auch bei ausgeschaltetem Bildschirm). */
    public void liveService(final boolean on) {
        ui.post(() -> {
            if (on) {
                if (Build.VERSION.SDK_INT >= 33 && !hasPermission(Manifest.permission.POST_NOTIFICATIONS)) {
                    requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 13);
                }
                LiveService.start(this);
                getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            } else {
                LiveService.stop(this);
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }
        });
    }

    public boolean openFile(String path) {
        return FileShareProvider.launch(this, path, false);
    }

    public boolean shareFile(String path) {
        return FileShareProvider.launch(this, path, true);
    }

    /** (3.9.4) Selbst-Update: geladene, geprüfte APK installieren (Python ruft das beim Start auf). */
    public boolean installApk(String path) {
        return SelfUpdate.install(this, path);
    }

    // ------------------------------------------------------------------ (3.9) Teilen → Tropfen
    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        deliverShare(intent);
    }

    /** (3.9.7) Wo die Datei auf dem Handy wirklich liegt – null, wenn sie aus einer Cloud oder dem Speicher einer anderen App kommt */
    private String echterPfad(Uri u) {
        try (android.os.ParcelFileDescriptor d = getContentResolver().openFileDescriptor(u, "r")) {
            String p = android.system.Os.readlink("/proc/self/fd/" + d.getFd());
            p = p.replaceFirst("^/data/media/(\\d+)/", "/storage/emulated/$1/").replaceFirst("^/mnt/user/\\d+/", "/storage/").replaceFirst("^/mnt/media_rw/", "/storage/");
            File f = new File(p);
            return p.startsWith("/storage/") && f.isFile() && f.canRead() && f.length() == d.getStatSize() ? p : null;
        } catch (Throwable t) { return null; }
    }

    /** Geteilten Text bzw. Dateien an die Oberfläche geben (Dateien werden in den App-Cache kopiert). Laufwerk-Dateien (.tlw) bleiben an ihrem Platz,
     *  sonst wäre verloren, was man darin ändert; geht das nicht, kommt eine Kopie nach „Download“. */
    private void deliverShare(Intent it) {
        if (it == null) return;
        String act = it.getAction();
        if (!Intent.ACTION_SEND.equals(act) && !Intent.ACTION_SEND_MULTIPLE.equals(act) && !Intent.ACTION_VIEW.equals(act)) return;
        new Thread(() -> {
            try {
                JSONObject j = new JSONObject();
                CharSequence txt = it.getCharSequenceExtra(Intent.EXTRA_TEXT);
                if (txt != null) j.put("text", txt.toString());
                java.util.ArrayList<Uri> uris = new java.util.ArrayList<>();
                if (Intent.ACTION_VIEW.equals(act) && it.getData() != null) uris.add(it.getData());
                if (Intent.ACTION_SEND.equals(act)) { Uri u = it.getParcelableExtra(Intent.EXTRA_STREAM); if (u != null) uris.add(u); }
                if (Intent.ACTION_SEND_MULTIPLE.equals(act)) { java.util.ArrayList<Uri> l = it.getParcelableArrayListExtra(Intent.EXTRA_STREAM); if (l != null) uris.addAll(l); }
                JSONArray files = new JSONArray();
                File dir = new File(getCacheDir(), "geteilt/" + System.currentTimeMillis());
                dir.mkdirs();
                for (Uri u : uris) {
                    String name = "datei";
                    try (android.database.Cursor c = getContentResolver().query(u, new String[]{android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                        if (c != null && c.moveToFirst() && !c.isNull(0)) name = c.getString(0);
                    } catch (Throwable ignore) { }
                    name = name.replaceAll("[/\\\\:*?\"<>|\\u0000-\\u001f]", "_");
                    File out = new File(dir, name);
                    if (name.toLowerCase(java.util.Locale.ROOT).endsWith(".tlw")) {
                        String da = echterPfad(u);
                        if (da != null) { files.put(da); continue; }
                        File unten = android.os.Environment.getExternalStoragePublicDirectory(android.os.Environment.DIRECTORY_DOWNLOADS);
                        if (unten.canWrite()) {
                            out = new File(unten, name);
                            for (int k = 2; out.exists(); k++) out = new File(unten, name.substring(0, name.length() - 4) + " (" + k + ").tlw");
                            j.put("kopie", out.getAbsolutePath());
                        }
                    }
                    try (java.io.InputStream in = getContentResolver().openInputStream(u); java.io.OutputStream o = new java.io.FileOutputStream(out)) {
                        byte[] b = new byte[1 << 16]; int n;
                        while (in != null && (n = in.read(b)) > 0) o.write(b, 0, n);
                    }
                    files.put(out.getAbsolutePath());
                }
                j.put("files", files);
                for (int k = 0; k < 100 && pyMain == null; k++) Thread.sleep(100);
                if (pyMain != null) pyMain.callAttr("on_share", j.toString());
            } catch (Throwable t) {
                Log.e(TAG, "Teilen", t);
            }
        }, "Tropfen-Teilen").start();
    }

    // ------------------------------------------------------------------ (3.9.7) Geräte-Sync über eine Datei in einer Cloud-App
    static final int REQ_DOKUMENT = 31;

    /** Google Drive, OneDrive, Dropbox, Nextcloud … geben anderen Apps keinen Ordner, aber einzelne Dateien über die Auswahl des Systems. Tropfen darf dann
     *  dauerhaft genau diese eine Datei lesen und schreiben. neu: dort anlegen. Antwort: main.on_dokument(Adresse, Name), beides leer = abgebrochen. */
    public void waehleDokument(final boolean neu, final String name) {
        ui.post(() -> {
            Intent i = new Intent(neu ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType(neu ? "application/octet-stream" : "*/*");
            if (neu) i.putExtra(Intent.EXTRA_TITLE, name);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
            try {
                startActivityForResult(i, REQ_DOKUMENT);
            } catch (android.content.ActivityNotFoundException e) {
                dokumentMelden("", "");
            }
        });
    }

    @Override
    protected void onActivityResult(int code, int antwort, Intent d) {
        super.onActivityResult(code, antwort, d);
        if (code != REQ_DOKUMENT) return;
        Uri u = antwort == RESULT_OK && d != null ? d.getData() : null;
        if (u == null) {
            dokumentMelden("", "");
            return;
        }
        try {
            getContentResolver().takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        } catch (SecurityException e) {
            Log.w(TAG, "Dokument nur bis zum Neustart", e);
        }
        String name = "";
        try (android.database.Cursor c = getContentResolver().query(u, new String[]{android.provider.OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) name = c.getString(0);
        } catch (Throwable ignore) { }
        dokumentMelden(u.toString(), name.isEmpty() ? "Datei" : name);
    }

    private void dokumentMelden(String adresse, String name) {
        PyObject m = pyMain;
        if (m == null) return;
        try {
            m.callAttr("on_dokument", adresse, name);
        } catch (Throwable t) {
            Log.e(TAG, "Dokument", t);
        }
    }

    /** Höchstens so viele Byte der Datei (eins mehr zeigt: Sie ist größer) */
    public byte[] liesDokument(String adresse, int hoechstens) throws java.io.IOException {
        try (java.io.InputStream in = getContentResolver().openInputStream(Uri.parse(adresse))) {
            if (in == null) throw new java.io.IOException("leer");
            java.io.ByteArrayOutputStream aus = new java.io.ByteArrayOutputStream();
            byte[] b = new byte[1 << 16];
            int n;
            while (aus.size() <= hoechstens && (n = in.read(b)) > 0) aus.write(b, 0, n);
            return aus.toByteArray();
        }
    }

    public void schreibDokument(String adresse, byte[] inhalt) throws java.io.IOException {
        try (java.io.OutputStream o = getContentResolver().openOutputStream(Uri.parse(adresse), "wt")) {      // t: der alte Inhalt fällt ganz weg
            if (o == null) throw new java.io.IOException("leer");
            o.write(inhalt);
        }
    }

    // ------------------------------------------------------------------ Lebenszyklus
    @Override
    protected void onResume() {
        super.onResume();
        systemMelden();
        if (web != null) web.evaluateJavascript("window.tkResume && tkResume()", null);
        PyObject m = pyMain;
        if (m != null) {
            try {
                m.callAttr("on_resume");
            } catch (Throwable t) {
                Log.e(TAG, "onResume", t);
            }
        }
    }

    /** Nicht mehr vorn (anderes Programm, Bildschirm aus): Auf Wunsch sperrt Tropfen sich dann (gui/wache.py). */
    @Override
    protected void onStop() {
        super.onStop();
        PyObject m = pyMain;
        if (m != null && !isChangingConfigurations()) {
            try {
                m.callAttr("on_stop");
            } catch (Throwable t) {
                Log.e(TAG, "onStop", t);
            }
        }
    }

    @Override
    protected void onDestroy() {
        PyObject m = pyMain;
        if (m != null) {
            try {
                m.callAttr("on_destroy", this);
            } catch (Throwable t) {
                Log.e(TAG, "onDestroy", t);
            }
        }
        if (web != null) {
            web.removeJavascriptInterface("TkBridge");
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }

    // ------------------------------------------------------------------ Zurück-Taste
    private void setupBack() {
        if (Build.VERSION.SDK_INT >= 33) {
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::handleBack);
        }
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        handleBack();
    }

    private void handleBack() {
        if (web == null) {
            finish();
            return;
        }
        web.evaluateJavascript("window.tkBack ? tkBack() : false", v -> {
            if (!"true".equals(v)) moveTaskToBack(true);
        });
    }

    // ------------------------------------------------------------------ Bildschirmränder (Android 15+: randlos)
    @SuppressWarnings("deprecation")
    private void setupBars() {
        Window w = getWindow();
        if (Build.VERSION.SDK_INT >= 30) {
            w.setDecorFitsSystemWindows(false);
        } else {
            w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
        if (Build.VERSION.SDK_INT < 35) {
            w.setStatusBarColor(Color.TRANSPARENT);
            w.setNavigationBarColor(Color.TRANSPARENT);
        }
    }

    /** Hintergrund hinter den Leisten und die Helligkeit ihrer Symbole (Uhrzeit, Akku, Zurück-Taste) */
    @SuppressWarnings("deprecation")
    private void faerben(int farbe, boolean dunkel) {
        wurzel.setBackgroundColor(farbe);
        topBar.setBackgroundColor(farbe);
        web.setBackgroundColor(farbe);
        // Android 7 kann keine dunklen Symbole in der Navigationsleiste zeichnen: dort bleibt sie auf hellem Grund schwarz
        bottomBar.setBackgroundColor(!dunkel && Build.VERSION.SDK_INT < 26 ? Color.BLACK : farbe);
        Window w = getWindow();
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = w.getInsetsController();
            int beide = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if (c != null) c.setSystemBarsAppearance(dunkel ? 0 : beide, beide);
        } else {
            int hell = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | (Build.VERSION.SDK_INT >= 26 ? View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : 0);
            int f = w.getDecorView().getSystemUiVisibility();
            w.getDecorView().setSystemUiVisibility(dunkel ? f & ~hell : f | hell);
        }
    }

    @SuppressWarnings("deprecation")
    private void setupInsets(final View root) {
        root.setOnApplyWindowInsetsListener((v, ins) -> {
            int top, bottom, left, right;
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = ins.getInsets(WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout());
                android.graphics.Insets ime = ins.getInsets(WindowInsets.Type.ime());
                top = bars.top;
                bottom = Math.max(bars.bottom, ime.bottom);
                left = bars.left;
                right = bars.right;
            } else {
                top = ins.getSystemWindowInsetTop();
                bottom = ins.getSystemWindowInsetBottom();
                left = ins.getSystemWindowInsetLeft();
                right = ins.getSystemWindowInsetRight();
            }
            topBar.getLayoutParams().height = top;
            bottomBar.getLayoutParams().height = bottom;
            topBar.requestLayout();
            bottomBar.requestLayout();
            v.setPadding(left, 0, right, 0);
            if (Build.VERSION.SDK_INT >= 30) return WindowInsets.CONSUMED;
            return ins.consumeSystemWindowInsets();
        });
    }
}
