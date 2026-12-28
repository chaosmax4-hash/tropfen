package de.tropfen.app;

import android.annotation.SuppressLint;
import android.app.PendingIntent;
import android.content.Intent;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

/**
 * (3.9.7) Kachel „Kopierter Text“: öffnet das kleine Fenster (ImText.java) mit dem, was gerade in der Zwischenablage liegt – einen Tropfen-Code liest es,
 * anderen Text verschlüsselt es und kopiert den Code zurück. Das geht mit jeder App. „Tropfen“ im Menü über markiertem Text zeigen ab Android 11 nur Apps, die
 * danach fragen (Paket-Sichtbarkeit). Die Kachel selbst sieht die Zwischenablage nicht; nachsehen darf erst das Fenster, wenn es vorn ist.
 */
public class TextKachel extends TileService {
    @Override
    public void onStartListening() {
        Tile t = getQsTile();
        if (t == null) return;
        t.setLabel(getString(R.string.kachel_text));
        t.setState(Tile.STATE_INACTIVE);
        t.updateTile();
    }

    @Override
    public void onClick() {
        if (isLocked()) unlockAndRun(this::oeffnen); else oeffnen();
    }

    @SuppressLint("StartActivityAndCollapseDeprecated")
    private void oeffnen() {
        Intent i = new Intent(this, ImText.class).setAction(ImText.KOPIERT).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(PendingIntent.getActivity(this, 1, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE));
        else startActivityAndCollapse(i);
    }
}
