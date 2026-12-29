"""Проверка обновлений по релизам GitHub."""

VERSION = "0.5.3"

JAVA = r'''package org.telegram.ui;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.Utilities;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;

public class MataUpdater {

    private static final String CURRENT = "@VERSION@";
    private static final String API = "https://api.github.com/repos/v0idty/MataGram/releases?per_page=1";
    private static final long PERIOD = 6 * 60 * 60 * 1000L;

    public static void check(Activity activity) {
        MataPlugins.showSafeNotice(activity);
        MataUsers.start(activity);
        final SharedPreferences prefs = activity.getSharedPreferences("mata_update", 0);
        final long now = System.currentTimeMillis();
        if (now - prefs.getLong("last", 0) < PERIOD) return;
        prefs.edit().putLong("last", now).apply();
        Utilities.globalQueue.postRunnable(() -> {
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(API).openConnection();
                c.setConnectTimeout(10000);
                c.setReadTimeout(10000);
                c.setRequestProperty("Accept", "application/vnd.github+json");
                c.setRequestProperty("User-Agent", "MataGram");
                if (c.getResponseCode() != 200) return;
                final StringBuilder body = new StringBuilder();
                try (BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
                    String line;
                    while ((line = r.readLine()) != null) body.append(line);
                }
                final JSONArray releases = new JSONArray(body.toString());
                if (releases.length() == 0) return;
                final JSONObject release = releases.getJSONObject(0);
                final String tag = release.getString("tag_name");
                if (!newer(tag, CURRENT)) return;
                String link = release.getString("html_url");
                final JSONArray assets = release.getJSONArray("assets");
                for (int i = 0; i < assets.length(); i++) {
                    final JSONObject asset = assets.getJSONObject(i);
                    if (asset.getString("name").endsWith(".apk")) {
                        link = asset.getString("browser_download_url");
                        break;
                    }
                }
                final String url = link;
                AndroidUtilities.runOnUIThread(() -> {
                    if (activity.isFinishing()) return;
                    final AlertDialog.Builder builder = new AlertDialog.Builder(activity);
                    builder.setTitle("Вышло обновление " + tag);
                    builder.setMessage("Скачать новую версию MataGram?");
                    builder.setPositiveButton("Скачать", (d, w) ->
                            activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))));
                    builder.setNegativeButton("Позже", null);
                    builder.show();
                });
            } catch (Exception e) {
                FileLog.e(e);
            } finally {
                if (c != null) c.disconnect();
            }
        });
    }

    private static boolean newer(String tag, String current) {
        final String[] a = tag.replaceFirst("^v", "").split("-")[0].split("\\.");
        final String[] b = current.split("\\.");
        for (int i = 0; i < Math.max(a.length, b.length); i++) {
            final int x = i < a.length ? Integer.parseInt(a[i]) : 0;
            final int y = i < b.length ? Integer.parseInt(b[i]) : 0;
            if (x != y) return x > y;
        }
        return false;
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataUpdater.java", JAVA.replace("@VERSION@", VERSION))
    launch = ui / "LaunchActivity.java"
    anchor = "        super.onResume();\n        WidgetMedia.onAppPaused(false);\n"
    write_text(launch, replace_once(read_text(launch), anchor,
               anchor + "        MataUpdater.check(this);\n", "update check"))
    print("MataGram update check was applied.")
