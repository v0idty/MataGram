# chat translation through Google or Microsoft instead of Telegram
TRANSLATE_JAVA = r'''package org.telegram.ui;

import android.content.Context;
import android.widget.EditText;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.Utilities;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MataTranslate {
    private static final String[] NAMES = {"Telegram", "Google", "Microsoft"};
    private static final ExecutorService pool = Executors.newFixedThreadPool(3);

    private static int service() {
        return MataPlugins.prefs().getInt("mata_translator", 0);
    }

    public static boolean active() {
        return service() != 0;
    }

    public static String name() {
        return NAMES[service()];
    }

    private static void set(int value, Runnable done) {
        MataPlugins.prefs().edit().putInt("mata_translator", value).apply();
        done.run();
    }

    public static void choose(Context context, Runnable done) {
        if (context == null) return;
        CharSequence[] items = NAMES.clone();
        items[service()] = "✓ " + NAMES[service()];
        new AlertDialog.Builder(context).setTitle("Сервис перевода чатов")
                .setItems(items, (dialog, which) -> {
                    if (which == 2) askKey(context, done);
                    else set(which, done);
                })
                .setNegativeButton("Отмена", null).show();
    }

    private static void askKey(Context context, Runnable done) {
        EditText field = new EditText(context);
        field.setSingleLine(true);
        field.setHint("ключ или ключ:регион");
        field.setText(MataPlugins.prefs().getString("mata_ms_key", ""));
        field.setTextColor(org.telegram.ui.ActionBar.Theme.getColor(org.telegram.ui.ActionBar.Theme.key_dialogTextBlack));
        new AlertDialog.Builder(context).setTitle("Ключ Azure Translator").setView(field)
                .setPositiveButton("Сохранить", (dialog, which) -> {
                    String key = field.getText().toString().trim();
                    if (key.isEmpty()) return;
                    MataPlugins.prefs().edit().putString("mata_ms_key", key).apply();
                    set(2, done);
                })
                .setNegativeButton("Отмена", null).show();
    }

    /** Calls done on the UI thread with null when the translation failed. */
    public static void translate(String text, String to, Utilities.Callback<String> done) {
        int service = service();
        pool.execute(() -> {
            String result = null;
            try {
                result = service == 2 ? microsoft(text, to) : google(text, to);
            } catch (Exception e) {
                FileLog.e(e);
            }
            String value = result;
            AndroidUtilities.runOnUIThread(() -> done.run(value));
        });
    }

    private static String google(String text, String to) throws Exception {
        HttpURLConnection c = open("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&dt=t&tl="
                + URLEncoder.encode(to, "UTF-8"));
        c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
        String answer = send(c, "q=" + URLEncoder.encode(text, "UTF-8"));
        JSONArray parts = new JSONArray(answer).getJSONArray(0);
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < parts.length(); i++) out.append(parts.getJSONArray(i).optString(0));
        return out.toString();
    }

    private static String microsoft(String text, String to) throws Exception {
        String lang = to.equalsIgnoreCase("zh-TW") ? "zh-Hant" : to.startsWith("zh") ? "zh-Hans"
                : to.equals("no") ? "nb" : to;
        String[] key = MataPlugins.prefs().getString("mata_ms_key", "").split(":", 2);
        HttpURLConnection c = open("https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&to="
                + URLEncoder.encode(lang, "UTF-8"));
        c.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
        c.setRequestProperty("Ocp-Apim-Subscription-Key", key[0].trim());
        if (key.length > 1) c.setRequestProperty("Ocp-Apim-Subscription-Region", key[1].trim());
        String answer = send(c, new JSONArray().put(new JSONObject().put("Text", text)).toString());
        return new JSONArray(answer).getJSONObject(0).getJSONArray("translations").getJSONObject(0).getString("text");
    }

    private static HttpURLConnection open(String url) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(10000);
        c.setReadTimeout(15000);
        c.setRequestMethod("POST");
        c.setDoOutput(true);
        return c;
    }

    private static String send(HttpURLConnection c, String body) throws Exception {
        try {
            try (OutputStream out = c.getOutputStream()) {
                out.write(body.getBytes("UTF-8"));
            }
            if (c.getResponseCode() != 200) throw new Exception("translate HTTP " + c.getResponseCode());
            try (InputStream in = c.getInputStream()) {
                ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                byte[] buffer = new byte[4096];
                for (int n; (n = in.read(buffer)) != -1; ) bytes.write(buffer, 0, n);
                return bytes.toString("UTF-8");
            }
        } finally {
            c.disconnect();
        }
    }
}
'''

# goes into TranslateController right before Telegram picks how to translate a batch of messages
BATCH_JAVA = '''                if (org.telegram.ui.MataTranslate.active()) {
                    final String target = pendingTranslation1.language;
                    for (int i = 0; i < pendingTranslation1.messageIds.size(); ++i) {
                        final int id = pendingTranslation1.messageIds.get(i);
                        final Utilities.Callback4<Boolean, Integer, TLRPC.TL_textWithEntities, String> done = pendingTranslation1.callbacks.get(i);
                        org.telegram.ui.MataTranslate.translate(pendingTranslation1.messageTexts.get(i).text, normalizeLanguage(target), result -> {
                            loadingTranslations.remove(id);
                            if (result != null) {
                                final TLRPC.TL_textWithEntities translated = new TLRPC.TL_textWithEntities();
                                translated.text = result;
                                done.run(isTranscription, id, translated, target);
                            } else {
                                toggleTranslatingDialog(dialogId, false);
                                NotificationCenter.getGlobalInstance().postNotificationName(NotificationCenter.showBulletin, Bulletin.TYPE_ERROR, getString(R.string.TranslationFailedAlert2));
                            }
                        });
                    }
                    return;
                }
'''


def add_translate(ui, read_text, write_text, replace_once):
    def change(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    write_text(ui / "MataTranslate.java", TRANSLATE_JAVA)
    controller = ui.parent / "messenger" / "TranslateController.java"
    method = "                final String method = getMessagesController().config.translationsAutoEnabled.get();\n"
    change(controller, method, BATCH_JAVA + method, "the chat translation request")

    # with another service the chat translation does not need Premium
    change(controller, "return isChatTranslateEnabled() && UserConfig.getInstance(currentAccount).isPremium();",
           "return isChatTranslateEnabled() && (org.telegram.ui.MataTranslate.active() || UserConfig.getInstance(currentAccount).isPremium());",
           "the translation premium check")
    change(controller, "            UserConfig.getInstance(currentAccount).isPremium() ||\n",
           "            org.telegram.ui.MataTranslate.active() || UserConfig.getInstance(currentAccount).isPremium() ||\n",
           "the chat premium check")

    button = ui / "Components" / "TranslateButton.java"
    change(button, "textView.setOnClickListener(e -> onButtonClick());",
           "textView.setOnClickListener(e -> {\n"
           "            if (org.telegram.ui.MataTranslate.active()) {\n"
           "                MessagesController.getInstance(currentAccount).getTranslateController().toggleTranslatingDialog(dialogId);\n"
           "                updateText();\n"
           "            } else {\n"
           "                onButtonClick();\n"
           "            }\n"
           "        });", "the translate bar click")
    change(button, "if (UserConfig.getInstance(currentAccount).isPremium() || chat != null && chat.autotranslation) {",
           "if (org.telegram.ui.MataTranslate.active() || UserConfig.getInstance(currentAccount).isPremium() || chat != null && chat.autotranslation) {",
           "the translate bar menu")
    change(button, "menuView.setImageResource(UserConfig.getInstance(currentAccount).isPremium() ||",
           "menuView.setImageResource(org.telegram.ui.MataTranslate.active() || UserConfig.getInstance(currentAccount).isPremium() ||",
           "the translate bar icon")
