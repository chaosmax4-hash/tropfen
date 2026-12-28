package de.tropfen.app;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.res.TypedArray;
import android.os.Build;
import android.os.Bundle;
import android.os.PersistableBundle;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * (3.9.7) „Tropfen“ im Menü über markiertem Text, in jeder App: Ein Tropfen-Code wird gleich hier gelesen; aus eigenem Text in einem Eingabefeld wird
 * ein Code, der ihn an derselben Stelle ersetzt. Dieses Fenster zeichnet nur; was zu tun ist, steht in tropfen/app/imtext.py. Es fragt nie nach
 * einem Passwort: Ist Tropfen gesperrt, öffnet es Tropfen selbst mit dem Text. Verschwindet es aus dem Blick, schließt es sich.
 * Dasselbe Fenster öffnet die Kachel „Kopierter Text“ für das, was in der Zwischenablage liegt.
 */
public class ImText extends Activity {
    /** Auftrag der Kachel „Kopierter Text“ (TextKachel.java): nimmt, was in der Zwischenablage liegt, und legt den Code dorthin zurück */
    static final String KOPIERT = "de.tropfen.app.KOPIERT";
    private static final ExecutorService RECHNER = Executors.newSingleThreadExecutor();
    private String text, args;
    private boolean nurLesen, kopiert;
    private JSONObject texte = new JSONObject();
    private TextView gross, klein;
    private Spinner wahl;
    private ProgressBar warten;
    private LinearLayout knoepfe;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        kopiert = KOPIERT.equals(getIntent().getAction());
        CharSequence t = getIntent().getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT);
        if (!kopiert && (!Intent.ACTION_PROCESS_TEXT.equals(getIntent().getAction()) || t == null || t.toString().trim().isEmpty())) { finish(); return; }
        text = kopiert ? null : t.toString();
        nurLesen = getIntent().getBooleanExtra(Intent.EXTRA_PROCESS_TEXT_READONLY, false);
        setTitle(R.string.app_name);
        int r = dp(24);
        LinearLayout f = new LinearLayout(this);
        f.setOrientation(LinearLayout.VERTICAL);
        f.setPadding(r, dp(8), r, dp(8));
        gross = new TextView(this);
        gross.setTextSize(17);
        gross.setTextIsSelectable(true);
        TypedArray farbe = obtainStyledAttributes(new int[] {android.R.attr.textColorPrimary});
        gross.setTextColor(farbe.getColorStateList(0));
        farbe.recycle();
        klein = new TextView(this);
        klein.setPadding(0, dp(8), 0, 0);
        wahl = new Spinner(this);
        wahl.setMinimumHeight(dp(48));
        warten = new ProgressBar(this);
        knoepfe = new LinearLayout(this);
        knoepfe.setGravity(Gravity.END);
        ScrollView s = new ScrollView(this);
        s.setFocusable(false);                                       // sonst malt Android einen grauen Kasten dahinter
        LinearLayout in = new LinearLayout(this);
        in.setOrientation(LinearLayout.VERTICAL);
        in.addView(gross);
        in.addView(klein);
        in.addView(wahl, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        in.addView(warten);
        s.addView(in);
        f.addView(s, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        f.addView(knoepfe, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        setContentView(f);
        zeigen(null, null, false);
        try { args = MainActivity.buildArgs(this).toString(); } catch (Exception e) { args = "{}"; }
        if (!kopiert) rechnen("lage", "", this::lage);
    }

    /** Die Zwischenablage darf eine App erst lesen, wenn ihr Fenster vorn ist */
    @Override
    public void onWindowFocusChanged(boolean hat) {
        super.onWindowFocusChanged(hat);
        if (!hat || !kopiert || text != null) return;
        ClipData c = getSystemService(ClipboardManager.class).getPrimaryClip();
        CharSequence t = c != null && c.getItemCount() > 0 ? c.getItemAt(0).coerceToText(this) : null;
        text = t == null ? "" : t.toString();
        rechnen("lage", "", this::lage);
    }

    private void ablegen(String was, boolean geheim) {
        ClipData c = ClipData.newPlainText("Tropfen", was);
        if (geheim && Build.VERSION.SDK_INT >= 24) {                 // keine Vorschau, kein Verlauf der Tastatur (wie setClipboardGeheim)
            PersistableBundle x = new PersistableBundle();
            x.putBoolean("android.content.extra.IS_SENSITIVE", true);
            c.getDescription().setExtras(x);
        }
        getSystemService(ClipboardManager.class).setPrimaryClip(c);
    }

    private int dp(int n) {
        return Math.round(n * getResources().getDisplayMetrics().density);
    }

    private String wort(String k) {
        return texte.optString(k, "");
    }

    interface Fertig { void da(JSONObject r) throws Exception; }

    private void rechnen(String was, String name, Fertig fertig) {
        RECHNER.execute(() -> {
            JSONObject r;
            try {
                r = new JSONObject(MainActivity.python(this).callAttr("im_text", args, was, text, name, nurLesen).toString());
            } catch (Throwable e) {
                Log.e(MainActivity.TAG, "ImText", e);
                r = new JSONObject();
                try { r.put("fehler", String.valueOf(e.getMessage())); } catch (Exception egal) { }
            }
            final JSONObject x = r;
            runOnUiThread(() -> {
                if (isFinishing()) return;
                try {
                    if (x.has("fehler")) { zeigen(x.getString("fehler"), null, true); knopf(wort("zu"), v -> finish()); } else fertig.da(x);
                } catch (Exception e) { Log.e(MainActivity.TAG, "ImText", e); finish(); }
            });
        });
    }

    private void zeigen(String oben, String unten, boolean fertig) {
        gross.setText(oben);
        gross.setVisibility(oben == null ? View.GONE : View.VISIBLE);
        klein.setText(unten);
        klein.setVisibility(unten == null || unten.isEmpty() ? View.GONE : View.VISIBLE);
        warten.setVisibility(fertig ? View.GONE : View.VISIBLE);
        wahl.setVisibility(View.GONE);
        knoepfe.removeAllViews();
    }

    private void knopf(String aufschrift, View.OnClickListener tun) {
        Button b = new Button(this, null, android.R.attr.borderlessButtonStyle);
        b.setText(aufschrift);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTextColor(getColor(R.color.tropfen_blue));
        b.setMinimumHeight(dp(48));
        b.setOnClickListener(tun);
        knoepfe.addView(b);
    }

    private void lage(JSONObject r) throws Exception {
        texte = r.getJSONObject("texte");
        switch (r.getString("tun")) {
            case "auf":
                zeigen(r.getString("satz"), null, true);
                knopf(wort("zu"), v -> finish());
                knopf(wort("auf"), v -> {
                    startActivity(new Intent(this, MainActivity.class).setAction(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                    finish();
                });
                break;
            case "lesen":
                zeigen(null, wort("warte"), false);
                rechnen("lesen", "", this::gelesen);
                break;
            case "schreiben":
                schreiben(r);
                break;
            default:
                zeigen(r.getString("satz"), null, true);
                knopf(wort("zu"), v -> finish());
        }
    }

    private void gelesen(JSONObject r) throws Exception {
        final String klar = r.getString("text");
        zeigen(klar, r.getString("satz"), true);
        knopf(wort("kopieren"), v -> {
            ablegen(klar, true);
            ((Button) v).setText(wort("kopiert"));
        });
        knopf(wort("zu"), v -> finish());
    }

    private void schreiben(JSONObject r) throws Exception {
        JSONArray n = r.getJSONArray("namen"), schwach = r.getJSONArray("schwach");
        final String[] namen = new String[n.length()];
        for (int i = 0; i < namen.length; i++) namen[i] = n.getString(i);
        zeigen(kopiert ? r.getString("vorschau") : null, wort("fuer"), true);      // zuletzt kopiert hat man vielleicht etwas ganz anderes
        ArrayAdapter<String> a = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, namen);
        a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        wahl.setAdapter(a);
        wahl.setSelection(r.getInt("gewaehlt"));
        wahl.setContentDescription(wort("fuer"));
        wahl.setVisibility(View.VISIBLE);
        wahl.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override
            public void onItemSelected(AdapterView<?> p, View v, int i, long id) {
                klein.setText(schwach.optBoolean(i) ? wort("fuer") + "\n" + wort("schwach") : wort("fuer"));
            }

            @Override
            public void onNothingSelected(AdapterView<?> p) { }
        });
        knopf(wort("zu"), v -> finish());
        knopf(wort("ver"), v -> {
            String name = namen[wahl.getSelectedItemPosition()];
            zeigen(null, wort("warte"), false);
            rechnen("schreiben", name, x -> {
                if (kopiert) {
                    ablegen(x.getString("text"), false);
                    zeigen(wort("fertig"), null, true);
                    knopf(wort("zu"), w -> finish());
                    return;
                }
                setResult(RESULT_OK, new Intent().putExtra(Intent.EXTRA_PROCESS_TEXT, x.getString("text")));      // ersetzt den markierten Text
                finish();
            });
        });
    }

    @Override
    protected void onStop() {
        super.onStop();
        if (!isChangingConfigurations()) finish();                   // Klartext bleibt nicht hinter anderen Fenstern stehen
    }
}
