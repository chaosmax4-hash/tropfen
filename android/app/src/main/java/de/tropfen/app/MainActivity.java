package de.tropfen.app;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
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
    private View topBar, bottomBar;
    private PyObject pyMain;
    private final Handler ui = new Handler(Looper.getMainLooper());
    /** WebView -> Python in EINEM eigenen Faden: die WebView wartet nie auf Python, die Reihenfolge bleibt. */
    private final ExecutorService toPython = Executors.newSingleThreadExecutor();

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xFFEEF1F5);
        topBar = new View(this);
        topBar.setBackgroundColor(0xFF1764C0);
        bottomBar = new View(this);
        bottomBar.setBackgroundColor(0xFFEEF1F5);
        web = new WebView(this);
        root.addView(topBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        root.addView(web, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(bottomBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0));
        setContentView(root);
        setupBars();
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
    private void startPython() {
        try {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            pyMain = Python.getInstance().getModule("tropfen_android.main");
            pyMain.callAttr("start", this, buildArgs().toString());
        } catch (Throwable t) {
            Log.e(TAG, "Python-Start fehlgeschlagen", t);
            final String text = Log.getStackTraceString(t);
            ui.postDelayed(() -> showFatal(text), 800);
        }
    }

    private JSONObject buildArgs() throws Exception {
        JSONObject a = new JSONObject();
        Intent it = getIntent();
        a.put("storage", Environment.getExternalStorageDirectory().getAbsolutePath());
        a.put("download", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).getAbsolutePath());
        a.put("documents", Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOCUMENTS).getAbsolutePath());
        File app = getExternalFilesDir(null);
        a.put("appfiles", app != null ? app.getAbsolutePath() : getFilesDir().getAbsolutePath());
        a.put("files", getFilesDir().getAbsolutePath());
        a.put("cache", getCacheDir().getAbsolutePath());
        JSONArray vols = new JSONArray();
        File[] dirs = getExternalFilesDirs(null);
        for (int i = 1; i < dirs.length; i++) {
            if (dirs[i] == null) continue;
            String p = dirs[i].getAbsolutePath();
            int k = p.indexOf("/Android/data/");
            if (k > 0) vols.put(new JSONArray().put(i == 1 ? "SD-Karte" : "SD-Karte " + i).put(p.substring(0, k)));
        }
        a.put("volumes", vols);
        a.put("selftest", it != null && it.getBooleanExtra("selftest", false));
        if (it != null && it.getStringExtra("view") != null) a.put("view", it.getStringExtra("view"));
        a.put("sdk", Build.VERSION.SDK_INT);
        a.put("model", Build.MANUFACTURER + " " + Build.MODEL);
        return a;
    }

    /** Python -> WebView (aus beliebigem Faden). */
    public void toJs(final String json) {
        ui.post(() -> {
            if (web != null) web.evaluateJavascript("tkRecv(" + JSONObject.quote(json) + ")", null);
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
    }

    // ------------------------------------------------------------------ Zwischenablage
    public void setClipboard(final String text) {
        ui.post(() -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Tropfen", text));
        });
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

    /** Geteilten Text bzw. Dateien an die Oberfläche geben (Dateien werden in den App-Cache kopiert). */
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

    // ------------------------------------------------------------------ Lebenszyklus
    @Override
    protected void onResume() {
        super.onResume();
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
            WindowInsetsController c = w.getInsetsController();
            if (c != null) {
                c.setSystemBarsAppearance(WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS,
                        WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                                | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS);
            }
        } else {
            int f = View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION;
            if (Build.VERSION.SDK_INT >= 26) f |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            w.getDecorView().setSystemUiVisibility(f);
        }
        if (Build.VERSION.SDK_INT < 35) {
            w.setStatusBarColor(Color.TRANSPARENT);
            w.setNavigationBarColor(Color.TRANSPARENT);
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
