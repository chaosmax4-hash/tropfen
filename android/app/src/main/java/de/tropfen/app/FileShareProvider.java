package de.tropfen.app;

import android.app.Activity;
import android.content.ClipData;
import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import android.util.Log;
import android.webkit.MimeTypeMap;

import java.io.File;
import java.io.FileNotFoundException;
import java.util.List;
import java.util.Locale;

/**
 * Gibt einzelne Dateien NUR LESEND an andere Apps weiter („Öffnen mit …“, „Teilen …“). Nicht exportiert: andere
 * Apps erreichen nur die URIs, für die Tropfen ausdrücklich eine Leseerlaubnis erteilt.
 */
public class FileShareProvider extends ContentProvider {

    static Uri uriFor(Activity a, File f) {
        return new Uri.Builder().scheme("content").authority(a.getPackageName() + ".files")
                .appendPath("f").appendPath(f.getAbsolutePath()).build();
    }

    static String mimeOf(String name) {
        int dot = name.lastIndexOf('.');
        if (dot >= 0) {
            String ext = name.substring(dot + 1).toLowerCase(Locale.ROOT);
            String m = MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
            if (m != null) return m;
            if (ext.equals("trpf")) return "application/octet-stream";
            if (ext.equals("json")) return "application/json";
        }
        return "application/octet-stream";
    }

    static boolean launch(final Activity a, String path, final boolean share) {
        File f = new File(path);
        if (!f.isFile()) return false;
        final Uri u = uriFor(a, f);
        final String mime = mimeOf(f.getName());
        final Intent i;
        if (share) {
            i = new Intent(Intent.ACTION_SEND);
            i.setType(mime);
            i.putExtra(Intent.EXTRA_STREAM, u);
            i.setClipData(ClipData.newRawUri(f.getName(), u));
        } else {
            i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(u, mime);
        }
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        a.runOnUiThread(() -> {
            try {
                a.startActivity(Intent.createChooser(i, MainActivity.text(share ? "Teilen" : "Öffnen mit")));
            } catch (Exception e) {
                Log.e("Tropfen", "Öffnen/Teilen", e);
            }
        });
        return true;
    }

    private static File fileOf(Uri uri) throws FileNotFoundException {
        List<String> seg = uri.getPathSegments();
        if (seg.size() < 2 || !"f".equals(seg.get(0))) throw new FileNotFoundException(String.valueOf(uri));
        File f = new File(seg.get(1));
        if (!f.isFile()) throw new FileNotFoundException(f.getPath());
        return f;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (mode != null && !mode.equals("r")) throw new FileNotFoundException("nur lesend");
        return ParcelFileDescriptor.open(fileOf(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection, String[] args, String sort) {
        File f;
        try {
            f = fileOf(uri);
        } catch (FileNotFoundException e) {
            return null;
        }
        String[] cols = projection != null ? projection
                : new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(cols, 1);
        Object[] row = new Object[cols.length];
        for (int k = 0; k < cols.length; k++) {
            if (OpenableColumns.DISPLAY_NAME.equals(cols[k])) row[k] = f.getName();
            else if (OpenableColumns.SIZE.equals(cols[k])) row[k] = f.length();
        }
        c.addRow(row);
        return c;
    }

    @Override
    public String getType(Uri uri) {
        try {
            return mimeOf(fileOf(uri).getName());
        } catch (FileNotFoundException e) {
            return null;
        }
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] args) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] args) {
        return 0;
    }
}
