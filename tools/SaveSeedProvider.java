package eclipse.offline.seed;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.util.Log;
import java.io.*;

public final class SaveSeedProvider extends ContentProvider {
    private static final String TAG = "EclipseSaveSeed";
    private static boolean existing(File root) {
        if (root == null) return false;
        File dir = new File(root, "userdata");
        return new File(dir,"users.xml").exists()
            || new File(dir,"users.xml.bak").exists()
            || new File(dir,"users.xml.tmp").exists()
            || new File(root,"users.xml").exists()
            || new File(root,"users.xml.bak").exists();
    }
    @Override public boolean onCreate() {
        Context c = getContext();
        if (c == null) return false;
        File external = c.getExternalFilesDir(null);
        File internal = c.getFilesDir();
        // Unity persistentDataPath on Android uses getExternalFilesDir.
        // Fall back to the internal app files directory if unavailable.
        File root = external != null ? external : internal;
        if (root == null || existing(external) || existing(internal)) {
            Log.i(TAG, "Existing profile preserved or storage unavailable");
            return true;
        }
        File dir = new File(root, "userdata");
        File target = new File(dir, "users.xml");
        File temp = new File(dir, "users.xml.seed-tmp");
        try {
            if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot create userdata");
            try (InputStream in = c.getAssets().open("eclipse_seed/users.xml");
                 FileOutputStream out = new FileOutputStream(temp)) {
                byte[] buf = new byte[16384];
                for(int n; (n=in.read(buf))!=-1;) out.write(buf,0,n);
                out.getFD().sync();
            }
            if (existing(external) || existing(internal)) {
                temp.delete();
                return true;
            }
            // No game code runs yet; fail closed if a file appears concurrently.
            if (!target.createNewFile()) { temp.delete(); return true; }
            if (!temp.renameTo(target)) {
                target.delete();
                throw new IOException("Cannot install save");
            }
            Log.i(TAG, "Bundled encrypted users.xml installed in userdata before Unity startup");
        } catch (Exception e) {
            temp.delete();
            Log.e(TAG,"Could not seed profile",e);
        }
        return true;
    }
    @Override public Cursor query(Uri u,String[] p,String s,String[] a,String o) {return null;}
    @Override public String getType(Uri u) {return null;}
    @Override public Uri insert(Uri u,ContentValues v) {throw new UnsupportedOperationException();}
    @Override public int delete(Uri u,String s,String[] a) {throw new UnsupportedOperationException();}
    @Override public int update(Uri u,ContentValues v,String s,String[] a) {throw new UnsupportedOperationException();}
}
