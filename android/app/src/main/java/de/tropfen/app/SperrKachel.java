package de.tropfen.app;

import android.app.StatusBarManager;
import android.content.ComponentName;
import android.content.Context;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;
import android.util.Log;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

/**
 * (3.9.7) Kachel in den Schnelleinstellungen (Leiste von oben): sperrt Tropfen sofort, egal, welche App gerade vorn ist – das Gegenstück
 * zur Taste und zum Symbol neben der Uhr am PC (tropfen/data/ueberall.py). Läuft Tropfen nicht, ist auch nichts offen.
 */
public class SperrKachel extends TileService {
    private static PyObject python() {
        return Python.isStarted() ? Python.getInstance().getModule("tropfen_android.main") : null;
    }

    private void zeigen(boolean offen) {
        Tile t = getQsTile();
        if (t == null) return;
        t.setLabel(getString(R.string.kachel));
        t.setState(offen ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        t.updateTile();
    }

    @Override
    public void onStartListening() {
        boolean offen = false;
        try {
            PyObject p = python();
            offen = p != null && p.callAttr("ist_offen").toBoolean();
        } catch (Throwable e) {
            Log.w(MainActivity.TAG, "Kachel", e);
        }
        zeigen(offen);
    }

    @Override
    public void onClick() {
        try {
            PyObject p = python();
            if (p != null) p.callAttr("on_sperren");
            zeigen(false);
        } catch (Throwable e) {
            Log.w(MainActivity.TAG, "Kachel", e);
        }
    }

    /** Android fragt den Benutzer, ob er diese Kachel haben will – oder die zweite, „Kopierter Text“ (ab Android 13); false: selbst hinzufügen */
    static boolean anbieten(MainActivity a, boolean text) {
        if (Build.VERSION.SDK_INT < 33) return false;
        StatusBarManager m = (StatusBarManager) a.getSystemService(Context.STATUS_BAR_SERVICE);
        m.requestAddTileService(new ComponentName(a, text ? TextKachel.class : SperrKachel.class), a.getString(text ? R.string.kachel_text : R.string.kachel), Icon.createWithResource(a, R.drawable.ic_stat), a.getMainExecutor(), x -> { });
        return true;
    }
}
