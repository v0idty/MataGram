"""ИИ-сервисы по своему API-ключу: сервисы, роли, история."""

JAVA = r'''package org.telegram.ui;

import android.content.Context;
import android.content.SharedPreferences;
import android.text.InputType;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.ui.ActionBar.AlertDialog;
import org.telegram.ui.ActionBar.Theme;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

public final class MataAi {
    private static final String[] PROVIDERS = {"Gemini", "OpenAI", "OpenRouter", "Perplexity", "Свой"};
    private static final String[] URLS = {"https://generativelanguage.googleapis.com/v1beta/openai",
            "https://api.openai.com/v1", "https://openrouter.ai/api/v1", "https://api.perplexity.ai", ""};
    private static final String[] MODELS = {"gemini-3.5-flash", "gpt-5-mini", "openai/gpt-5-mini", "sonar", ""};
    private static final String[][] ROLES = {
            {"Assistant", "You are a helpful personal assistant in a messenger. Answer in the user's language."},
            {"Summarizer", "Summarize the provided message or text briefly, in its language."},
            {"Proofreader", "Proofread and improve the user's text. Return only the corrected text."}};

    // a separate file whose name does not start with "mata", so API keys never get into the backup
    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("ai_services", Context.MODE_PRIVATE);
    }

    private static JSONArray list(String key) {
        try {
            return new JSONArray(prefs().getString(key, "[]"));
        } catch (Exception e) {
            return new JSONArray();
        }
    }

    private static void save(String key, JSONArray value) {
        prefs().edit().putString(key, value.toString()).apply();
    }

    private static JSONObject service() {
        JSONArray all = list("services");
        JSONObject s = all.optJSONObject(prefs().getInt("service", 0));
        return s != null ? s : all.optJSONObject(0);
    }

    public static boolean ready() {
        return service() != null;
    }

    public static String hint() {
        JSONObject s = service();
        return s == null ? "Добавь свой API-ключ" : s.optString("name") + " • " + s.optString("model");
    }

    private static boolean history() {
        return prefs().getBoolean("history_on", false);
    }

    private static JSONArray roles() {
        JSONArray all = new JSONArray();
        for (String[] r : ROLES) {
            all.put(new JSONArray().put(r[0]).put(r[1]));
        }
        JSONArray own = list("roles");
        for (int i = 0; i < own.length(); i++) all.put(own.opt(i));
        return all;
    }

    private static JSONArray role() {
        JSONArray all = roles();
        JSONArray r = all.optJSONArray(prefs().getInt("role", 0));
        return r != null ? r : all.optJSONArray(0);
    }

    public static void open(Context context, Runnable done) {
        if (context == null) return;
        CharSequence[] items = {"Спросить ИИ", "Сервисы", "Роль: " + role().optString(0),
                "История сообщений: " + (history() ? "вкл." : "выкл.")};
        new AlertDialog.Builder(context).setTitle("AI Chat").setItems(items, (dialog, which) -> {
            if (which == 0) {
                prompt(context, done);
            } else if (which == 1) {
                services(context, done);
            } else if (which == 2) {
                chooseRole(context, done);
            } else {
                boolean on = !history();
                SharedPreferences.Editor editor = prefs().edit().putBoolean("history_on", on);
                if (!on) editor.remove("history");
                editor.apply();
                open(context, done);
            }
        }).setNegativeButton("Закрыть", null).show();
    }

    private static void services(Context context, Runnable done) {
        JSONArray all = list("services");
        CharSequence[] items = new CharSequence[all.length() + (all.length() > 0 ? 2 : 1)];
        int current = prefs().getInt("service", 0);
        for (int i = 0; i < all.length(); i++) {
            JSONObject s = all.optJSONObject(i);
            items[i] = (i == current ? "✓ " : "") + s.optString("name") + " • " + s.optString("model");
        }
        items[all.length()] = "+ Новый сервис";
        if (all.length() > 0) items[all.length() + 1] = "Удалить выбранный";
        new AlertDialog.Builder(context).setTitle("Сервисы").setItems(items, (dialog, which) -> {
            if (which < all.length()) {
                prefs().edit().putInt("service", which).apply();
                done.run();
            } else if (which == all.length()) {
                new AlertDialog.Builder(context).setTitle("Провайдер")
                        .setItems(PROVIDERS.clone(), (d, p) -> newService(context, p, done)).show();
            } else {
                all.remove(current < all.length() ? current : 0);
                save("services", all);
                prefs().edit().putInt("service", 0).apply();
                done.run();
            }
        }).setNegativeButton("Отмена", null).show();
    }

    private static EditText field(Context context, LinearLayout box, String hint, String value) {
        EditText field = new EditText(context);
        field.setHint(hint);
        field.setText(value);
        field.setSingleLine(true);
        field.setTextColor(Theme.getColor(Theme.key_dialogTextBlack));
        field.setHintTextColor(Theme.getColor(Theme.key_dialogTextGray));
        box.addView(field, new LinearLayout.LayoutParams(-1, -2));
        return field;
    }

    private static LinearLayout box(Context context) {
        LinearLayout box = new LinearLayout(context);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(AndroidUtilities.dp(24), 0, AndroidUtilities.dp(24), 0);
        return box;
    }

    private static void newService(Context context, int provider, Runnable done) {
        LinearLayout box = box(context);
        EditText url = field(context, box, "Адрес API (https://…/v1)", URLS[provider]);
        EditText model = field(context, box, "Модель", MODELS[provider]);
        EditText key = field(context, box, "API-ключ", "");
        key.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        new AlertDialog.Builder(context).setTitle(PROVIDERS[provider]).setView(box)
                .setPositiveButton("Сохранить", (dialog, which) -> {
                    String u = url.getText().toString().trim().replaceAll("/+$", "");
                    String m = model.getText().toString().trim();
                    String k = key.getText().toString().trim();
                    if (!u.startsWith("https://") || m.isEmpty() || k.isEmpty()) {
                        Toast.makeText(context, "Нужны адрес https, модель и ключ", Toast.LENGTH_LONG).show();
                        return;
                    }
                    try {
                        JSONArray all = list("services");
                        all.put(new JSONObject().put("name", PROVIDERS[provider]).put("url", u).put("model", m).put("key", k));
                        save("services", all);
                        prefs().edit().putInt("service", all.length() - 1).apply();
                        done.run();
                    } catch (Exception e) {
                        FileLog.e(e);
                    }
                })
                .setNegativeButton("Отмена", null).show();
    }

    private static void chooseRole(Context context, Runnable done) {
        JSONArray all = roles();
        CharSequence[] items = new CharSequence[all.length() + 1];
        for (int i = 0; i < all.length(); i++) {
            items[i] = (i == prefs().getInt("role", 0) ? "✓ " : "") + all.optJSONArray(i).optString(0);
        }
        items[all.length()] = "+ Новая роль";
        new AlertDialog.Builder(context).setTitle("Роли").setItems(items, (dialog, which) -> {
            if (which < all.length()) {
                prefs().edit().putInt("role", which).apply();
                open(context, done);
                return;
            }
            LinearLayout box = box(context);
            EditText name = field(context, box, "Название", "");
            EditText text = field(context, box, "Инструкция для ИИ", "");
            new AlertDialog.Builder(context).setTitle("Новая роль").setView(box)
                    .setPositiveButton("Сохранить", (d, w) -> {
                        String n = name.getText().toString().trim();
                        String t = text.getText().toString().trim();
                        if (n.isEmpty() || t.isEmpty()) return;
                        JSONArray own = list("roles");
                        own.put(new JSONArray().put(n).put(t));
                        save("roles", own);
                        prefs().edit().putInt("role", ROLES.length + own.length() - 1).apply();
                        open(context, done);
                    })
                    .setNegativeButton("Отмена", null).show();
        }).setNegativeButton("Отмена", null).show();
    }

    private static void prompt(Context context, Runnable done) {
        if (!ready()) {
            services(context, done);
            return;
        }
        LinearLayout box = box(context);
        EditText question = field(context, box, "Твой вопрос или текст", "");
        question.setSingleLine(false);
        question.setMaxLines(6);
        new AlertDialog.Builder(context).setTitle(role().optString(0)).setView(box)
                .setPositiveButton("Отправить", (dialog, which) -> {
                    String text = question.getText().toString().trim();
                    if (!text.isEmpty()) ask(context, text);
                })
                .setNegativeButton("Отмена", null).show();
    }

    private static void ask(Context context, String text) {
        JSONObject service = service();
        String system = role().optString(1);
        boolean keep = history();
        JSONArray past = keep ? list("history") : new JSONArray();
        Toast.makeText(context, "Жду ответ…", Toast.LENGTH_SHORT).show();
        new Thread(() -> {
            String answer;
            boolean ok = false;
            try {
                JSONArray messages = new JSONArray().put(message("system", system));
                for (int i = 0; i < past.length(); i++) messages.put(past.get(i));
                messages.put(message("user", text));
                answer = request(service, messages);
                ok = true;
            } catch (Exception e) {
                FileLog.e(e);
                answer = "Ошибка: " + e.getMessage();
            }
            String result = answer;
            boolean success = ok;
            AndroidUtilities.runOnUIThread(() -> {
                if (success && keep && history()) remember(text, result);
                try {
                    new AlertDialog.Builder(context).setTitle(service.optString("name")).setMessage(result)
                            .setPositiveButton("Копировать", (d, w) -> AndroidUtilities.addToClipboard(result))
                            .setNegativeButton("Закрыть", null).show();
                } catch (Exception e) {
                    FileLog.e(e); // the screen was closed while waiting
                }
            });
        }).start();
    }

    private static JSONObject message(String role, String content) throws Exception {
        return new JSONObject().put("role", role).put("content", content);
    }

    private static void remember(String question, String answer) {
        try {
            JSONArray past = list("history");
            past.put(message("user", question)).put(message("assistant", answer));
            while (past.length() > 10) past.remove(0);
            save("history", past);
        } catch (Exception e) {
            FileLog.e(e);
        }
    }

    private static String request(JSONObject service, JSONArray messages) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(service.getString("url") + "/chat/completions").openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(90000);
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            c.setInstanceFollowRedirects(false);
            c.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            c.setRequestProperty("Authorization", "Bearer " + service.getString("key"));
            JSONObject body = new JSONObject().put("model", service.getString("model")).put("messages", messages);
            try (OutputStream out = c.getOutputStream()) {
                out.write(body.toString().getBytes("UTF-8"));
            }
            int code = c.getResponseCode();
            String answer = "";
            InputStream stream = code == 200 ? c.getInputStream() : c.getErrorStream();
            if (stream != null) {
                try (InputStream in = stream) {
                    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                    byte[] buffer = new byte[4096];
                    for (int n; (n = in.read(buffer)) != -1; ) bytes.write(buffer, 0, n);
                    answer = bytes.toString("UTF-8");
                }
            }
            if (code != 200) {
                throw new Exception("HTTP " + code + " " + answer.substring(0, Math.min(300, answer.length())));
            }
            return new JSONObject(answer).getJSONArray("choices").getJSONObject(0)
                    .getJSONObject("message").getString("content").trim();
        } finally {
            c.disconnect();
        }
    }
}
'''
