"""Зелёный значок MataGram у пользователей клиента. Список ID лежит на Cloudflare."""

# адрес воркера, например "https://matagram-badge.имя.workers.dev"; пока пусто, значок выключен
URL = "https://matagram-badge.arturuseinov67.workers.dev"

ICON = '''<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp" android:viewportWidth="1024" android:viewportHeight="1024">
    <path android:fillColor="#10B56D" android:pathData="M512,0a512,512 0,1 0,0 1024a512,512 0,1 0,0 -1024z"/>
    <group android:pivotX="484" android:pivotY="545" android:scaleX="1.25" android:scaleY="1.25"
        android:translateX="28" android:translateY="-33">
        <path android:fillColor="#FFFFFF" android:pathData="M510,773C480,708 450,650 410,608C375,572 320,548 260,521C220,502 222,446 260,433L668,292C708,278 747,318 735,358L597,770C582,808 528,811 510,773Z"/>
    </group>
</vector>
'''

CREATOR_ICON = '''<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">
    <path android:fillColor="#7C4DFF" android:pathData="M12,0a12,12 0,1 0,0 24a12,12 0,1 0,0 -24z"/>
    <path android:fillColor="#FFFFFF" android:pathData="M8.6,7.6C8.6,6.7 9.6,6.2 10.3,6.7L16.8,11.1C17.5,11.6 17.5,12.5 16.8,13L10.3,17.4C9.6,17.9 8.6,17.4 8.6,16.5Z"/>
    <path android:fillColor="#FFD54F" android:pathData="M17.5,3.8Q18,6 20.2,6.5Q18,7 17.5,9.2Q17,7 14.8,6.5Q17,6 17.5,3.8Z"/>
</vector>
'''

JAVA = r'''package org.telegram.ui;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.drawable.Drawable;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ImageSpan;
import android.view.View;
import android.view.ViewGroup;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.R;
import org.telegram.messenger.UserConfig;
import org.telegram.messenger.Utilities;
import org.telegram.ui.ActionBar.BaseFragment;
import org.telegram.ui.ActionBar.SimpleTextView;
import org.telegram.ui.Components.BulletinFactory;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.HashSet;
import java.util.Set;

public final class MataUsers {
    private static final String SERVER = "@URL@";
    private static volatile Set<String> ids;
    private static long checked;
    // контент-креаторы: чтобы добавить ещё одного, допиши ID через запятую
    private static final long[] CREATORS = {8545691206L};

    private static boolean creator(long userId) {
        for (long id : CREATORS) if (id == userId) return true;
        return false;
    }

    private static final class Badge extends ImageSpan {
        Badge(Drawable drawable) {
            super(drawable, ImageSpan.ALIGN_BOTTOM);
        }
    }

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_users", Context.MODE_PRIVATE);
    }

    public static boolean shared() {
        return prefs().getBoolean("share", false);
    }

    public static void toggle() {
        prefs().edit().putBoolean("share", !shared()).putBoolean("asked", true).apply();
        sync();
    }

    public static void start(Activity activity) {
        if (SERVER.isEmpty() || activity == null) return;
        refresh();
        if (!UserConfig.getInstance(UserConfig.selectedAccount).isClientActivated()) return;
        // новые установки: значок включён сразу; кто раньше нажал «Не надо», у того остаётся выключен
        if (!prefs().contains("share")) {
            prefs().edit().putBoolean("share", !prefs().getBoolean("asked", false))
                    .putBoolean("asked", true).apply();
        }
        sync();
    }

    private static HttpURLConnection open() throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(SERVER + "/badges").openConnection();
        c.setConnectTimeout(10000);
        c.setReadTimeout(10000);
        return c;
    }

    /** Sends the current choice for the selected account, only when it has changed. */
    private static void sync() {
        if (SERVER.isEmpty()) return;
        long id = UserConfig.getInstance(UserConfig.selectedAccount).getClientUserId();
        boolean on = shared();
        if (id <= 0 || prefs().getBoolean("sent_" + id, false) == on) return;
        Utilities.globalQueue.postRunnable(() -> {
            HttpURLConnection c = null;
            try {
                c = open();
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/json");
                try (OutputStream out = c.getOutputStream()) {
                    out.write(new JSONObject().put("id", id).put("on", on).toString().getBytes("UTF-8"));
                }
                if (c.getResponseCode() == 200) {
                    prefs().edit().putBoolean("sent_" + id, on).apply();
                    checked = 0;
                }
            } catch (Exception e) {
                FileLog.e(e);
            } finally {
                if (c != null) c.disconnect();
            }
        });
    }

    private static synchronized void refresh() {
        if (ids == null) ids = new HashSet<>(prefs().getStringSet("ids", new HashSet<>()));
        long now = System.currentTimeMillis();
        if (SERVER.isEmpty() || now - checked < 10 * 60 * 1000L) return;
        checked = now;
        Utilities.globalQueue.postRunnable(() -> {
            HttpURLConnection c = null;
            try {
                c = open();
                if (c.getResponseCode() != 200) return;
                StringBuilder body = new StringBuilder();
                try (BufferedReader in = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
                    for (String line; (line = in.readLine()) != null; ) body.append(line);
                }
                JSONArray list = new JSONArray(body.toString());
                Set<String> fresh = new HashSet<>();
                for (int i = 0; i < list.length(); i++) fresh.add(String.valueOf(list.getLong(i)));
                ids = fresh;
                prefs().edit().putStringSet("ids", fresh).apply();
            } catch (Exception e) {
                FileLog.e(e);
            } finally {
                if (c != null) c.disconnect();
            }
        });
    }

    private static boolean has(long userId) {
        refresh();
        return ids.contains(String.valueOf(userId));
    }

    public static CharSequence mark(CharSequence text, long userId) {
        boolean creator = creator(userId);
        if (text == null || !creator && (SERVER.isEmpty() || !has(userId))) return text;
        Drawable icon = ApplicationLoader.applicationContext.getDrawable(
                creator ? R.drawable.ic_badge_creator : R.drawable.ic_badge_mata);
        if (icon == null) return text;
        icon.setBounds(0, 0, AndroidUtilities.dp(16), AndroidUtilities.dp(16));
        SpannableStringBuilder result = new SpannableStringBuilder(text).append("  ");
        result.setSpan(new Badge(icon), result.length() - 1, result.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return result;
    }

    /** In a profile, a tap on the name with the badge explains it at the bottom of the screen. */
    public static CharSequence profile(BaseFragment fragment, CharSequence text, long userId) {
        if (creator(userId) || !SERVER.isEmpty() && has(userId)) {
            String about = creator(userId) ? "Контент-креатор MataGram" : "Это пользователь MataGram❤️";
            AndroidUtilities.runOnUIThread(() -> listen(fragment, fragment.getFragmentView(), about), 300);
        }
        return text;
    }

    private static void listen(BaseFragment fragment, View view, String about) {
        if (view instanceof SimpleTextView) {
            CharSequence text = ((SimpleTextView) view).getText();
            if (text instanceof Spanned && ((Spanned) text).getSpans(0, text.length(), Badge.class).length > 0) {
                view.setOnClickListener(v -> BulletinFactory.of(fragment)
                        .createSimpleBulletin(R.raw.chats_infotip, about).show());
            }
        } else if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) listen(fragment, group.getChildAt(i), about);
        }
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    main = upstream / "TMessagesProj" / "src" / "main"
    ui = main / "java" / "org" / "telegram" / "ui"
    write_text(ui / "MataUsers.java", JAVA.replace("@URL@", URL.rstrip("/")))
    write_text(main / "res" / "drawable" / "ic_badge_mata.xml", ICON)
    write_text(main / "res" / "drawable" / "ic_badge_creator.xml", CREATOR_ICON)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    # every place that already draws the developer badge goes through this method
    edit(ui / "MaterialGramBadges.java",
         "        if (text == null || context == null || userId <= 0) return text;\n",
         "        if (text == null || context == null || userId <= 0) return text;\n"
         "        text = MataUsers.mark(text, userId);\n",
         "the user badge")
    edit(ui / "ProfileActivity.java",
         "CharSequence newString = org.telegram.ui.MaterialGramBadges.name(UserObject.getUserName(user), user.id);",
         "CharSequence newString = org.telegram.ui.MataUsers.profile(this,\n"
         "                        org.telegram.ui.MaterialGramBadges.name(UserObject.getUserName(user), user.id), user.id);",
         "the badge tap")
    print("MataGram user badge was applied.")
