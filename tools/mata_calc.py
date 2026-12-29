"""Результаты вычислений прямо в поле ввода: «2+2=» и пробел."""

JAVA = r'''package org.telegram.ui;

import android.content.Context;
import android.text.Editable;
import android.text.TextWatcher;
import android.widget.EditText;

import org.json.JSONObject;
import org.telegram.messenger.FileLog;
import org.telegram.ui.ActionBar.AlertDialog;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.util.Calendar;
import java.util.Locale;
import java.util.TimeZone;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class MataCalc {
    private static final String[] CURRENCIES = {"Авто", "RUB", "USD", "EUR", "UAH", "KZT", "BYN"};
    private static JSONObject rates;
    private static long ratesTime;

    private static boolean flag(String key, boolean def) {
        return MataPlugins.prefs().getBoolean(key, def);
    }

    public static boolean enabled() {
        return flag("mata_calc", false);
    }

    public static String hint() {
        return enabled() ? "Напиши «2+2=» и нажми пробел" : "Выключено";
    }

    public static void open(Context context, Runnable done) {
        if (context == null) return;
        final String[] keys = {"mata_calc", "calc_math", "calc_money", "calc_units", "calc_time", "calc_group", "calc_degrees"};
        final String[] names = {"Показывать результат", "Калькулятор", "Валюты", "Единицы измерения",
                "Часовые пояса", "Разделять разряды", "Углы в градусах"};
        CharSequence[] items = new CharSequence[keys.length + 2];
        for (int i = 0; i < keys.length; i++) {
            items[i] = (flag(keys[i], i != 0) ? "✓ " : "    ") + names[i];
        }
        items[keys.length] = "Валюта по умолчанию: " + MataPlugins.prefs().getString("calc_currency", "Авто");
        items[keys.length + 1] = "Примеры";
        new AlertDialog.Builder(context).setTitle("Результаты вычислений").setItems(items, (dialog, which) -> {
            if (which < keys.length) {
                MataPlugins.prefs().edit().putBoolean(keys[which], !flag(keys[which], which != 0)).apply();
                done.run();
                open(context, done);
            } else if (which == keys.length) {
                new AlertDialog.Builder(context).setTitle("Валюта по умолчанию")
                        .setItems(CURRENCIES.clone(), (d, c) -> {
                            MataPlugins.prefs().edit().putString("calc_currency", CURRENCIES[c]).apply();
                            open(context, done);
                        }).show();
            } else {
                new AlertDialog.Builder(context).setTitle("Примеры")
                        .setMessage("После примера поставь «=» и пробел.\n\n(120 + 80) / 4\n√144 + 2^3\n2300 - 15%\n12% от 1200\n300к / 12\nhex(255)\n\n100€\n100 долларов в евро\n\n10 миль\n5 кг в фунтах\n90 мин\n\n18:00 utc\n12:00 в токио\nсейчас в нью-йорке\n\nУдаление сразу после вставки убирает результат.")
                        .setPositiveButton("Понятно", null).show();
            }
        }).setNegativeButton("Закрыть", null).show();
    }

    // Telegram's own setting, so distances in the whole client follow it too
    private static final String[] DISTANCES = {"Автоматически", "Километры", "Мили"};

    public static String distanceName() {
        int type = org.telegram.messenger.SharedConfig.distanceSystemType;
        return DISTANCES[type >= 0 && type < DISTANCES.length ? type : 0];
    }

    private static boolean miles() {
        int type = org.telegram.messenger.SharedConfig.distanceSystemType;
        if (type != 0) return type == 2;
        String country = Locale.getDefault().getCountry();
        return country.equals("US") || country.equals("LR") || country.equals("MM");
    }

    public static void chooseDistance(Context context, Runnable done) {
        if (context == null) return;
        CharSequence[] items = DISTANCES.clone();
        for (int i = 0; i < items.length; i++) {
            if (DISTANCES[i].equals(distanceName())) items[i] = "✓ " + DISTANCES[i];
        }
        new AlertDialog.Builder(context).setTitle("Мера расстояния").setItems(items, (dialog, which) -> {
            org.telegram.messenger.SharedConfig.distanceSystemType = which;
            org.telegram.messenger.ApplicationLoader.applicationContext
                    .getSharedPreferences("mainconfig", Context.MODE_PRIVATE)
                    .edit().putInt("distanceSystemType", which).apply();
            try {
                // drop the cached choice so it applies without a restart
                java.lang.reflect.Field cached = org.telegram.messenger.LocaleController.class.getDeclaredField("useImperialSystemType");
                cached.setAccessible(true);
                cached.set(null, null);
            } catch (Exception e) {
                FileLog.e(e);
            }
            done.run();
        }).setNegativeButton("Отмена", null).show();
    }

    public static void attach(EditText field) {
        field.addTextChangedListener(new TextWatcher() {
            private boolean trigger, own;
            private int cursor, from = -1, to = -1;
            private boolean erase;

            @Override
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {
                erase = !own && to > 0 && s.length() == to && start + count == to && after == count - 1;
            }

            @Override
            public void onTextChanged(CharSequence s, int start, int before, int count) {
                cursor = start + count;
                trigger = !own && count > before && cursor >= 2 && s.charAt(cursor - 1) == ' ' && s.charAt(cursor - 2) == '=';
            }

            @Override
            public void afterTextChanged(Editable s) {
                if (own) return;
                if (erase && from >= 0 && s.length() == to - 1) {
                    int a = from, b = to - 1;
                    from = to = -1;
                    erase = false;
                    field.post(() -> {
                        if (b > s.length()) return;
                        own = true;
                        s.delete(a, b);
                        own = false;
                    });
                    return;
                }
                from = to = -1;
                if (!trigger || !enabled()) return;
                trigger = false;
                final int at = cursor;
                final String before = s.subSequence(0, at - 2).toString();
                final String line = before.substring(before.lastIndexOf('\n') + 1).trim();
                final String snapshot = s.toString();
                solve(line, result -> field.post(() -> {
                    // the person kept typing while rates were loading
                    if (result == null || !s.toString().equals(snapshot)) return;
                    own = true;
                    s.insert(at, result);
                    own = false;
                    from = at;
                    to = at + result.length();
                    if (to != s.length()) from = to = -1;
                }));
            }
        });
    }

    private interface Result {
        void done(String text);
    }

    private static void solve(String raw, Result done) {
        if (raw.isEmpty() || raw.length() > 120) return;
        String line = raw.toLowerCase(Locale.ROOT).replace('ё', 'е').replaceAll("(?<=\\d),(?=\\d)", ".");
        try {
            String out = null;
            if (flag("calc_time", true)) out = time(line);
            if (out == null && flag("calc_units", true)) out = units(line);
            if (out != null) {
                done.done(out);
                return;
            }
            if (flag("calc_money", true) && money(line, done)) return;
            if (flag("calc_math", true)) done.done(math(line));
        } catch (Exception ignore) {
            // ordinary text that happens to end with "="
        }
    }

    private static String number(double v, int digits) {
        if (Double.isNaN(v) || Double.isInfinite(v)) throw new ArithmeticException();
        DecimalFormatSymbols symbols = new DecimalFormatSymbols(Locale.US);
        symbols.setDecimalSeparator(',');
        symbols.setGroupingSeparator(' ');
        StringBuilder pattern = new StringBuilder(flag("calc_group", true) ? "#,##0." : "0.");
        for (int i = 0; i < digits; i++) pattern.append('#');
        String out = new DecimalFormat(pattern.toString(), symbols).format(v);
        return out.equals("-0") ? "0" : out;
    }

    // ---- calculator ----

    private static String math(String line) {
        Matcher of = Pattern.compile("([\\d. ]+)% от ([\\d. ]+)").matcher(line);
        if (of.matches()) {
            return number(Double.parseDouble(of.group(1).trim()) * Double.parseDouble(of.group(2).trim()) / 100, 6);
        }
        Matcher base = Pattern.compile("(hex|oct|bin)\\((.+)\\)").matcher(line);
        if (base.matches()) {
            long v = Math.round(new Parser(base.group(2)).all());
            String kind = base.group(1);
            return kind.equals("hex") ? "0x" + Long.toHexString(v).toUpperCase(Locale.ROOT)
                    : kind.equals("oct") ? "0o" + Long.toOctalString(v) : "0b" + Long.toBinaryString(v);
        }
        Matcher dec = Pattern.compile("dec\\(([0-9a-z]+), *(\\d+)\\)").matcher(line);
        if (dec.matches()) return String.valueOf(Long.parseLong(dec.group(1), Integer.parseInt(dec.group(2))));
        // a lone number is not a calculation
        if (!line.matches(".*([+*/^√%(]|[\\d)] *-|[0-9](к|тыс|млн)).*")) return null;
        return number(new Parser(line).all(), 8);
    }

    private static final class Parser {
        private final String s;
        private int i, depth;
        private boolean percent;

        Parser(String s) {
            this.s = s;
        }

        private boolean eat(String t) {
            while (i < s.length() && s.charAt(i) == ' ') i++;
            if (!s.startsWith(t, i)) return false;
            i += t.length();
            return true;
        }

        double all() {
            double v = sum();
            eat("");
            if (i != s.length()) throw new ArithmeticException();
            return v;
        }

        private double sum() {
            if (++depth > 40) throw new ArithmeticException();
            double v = product();
            while (true) {
                int sign = eat("+") ? 1 : eat("-") || eat("−") ? -1 : 0;
                if (sign == 0) break;
                double b = product();
                v = percent ? v * (1 + sign * b) : v + sign * b;
            }
            depth--;
            percent = false;
            return v;
        }

        private double product() {
            double v = power();
            boolean single = percent;
            while (true) {
                if (eat("*") || eat("×")) v *= power();
                else if (eat("/") || eat("÷") || eat(":")) v /= power();
                else break;
                single = false;
            }
            percent = single;
            return v;
        }

        private double power() {
            if (eat("-")) return -power();
            double v = atom();
            if (eat("^")) {
                v = Math.pow(v, power());
                percent = false;
            }
            return v;
        }

        private double atom() {
            percent = false;
            double v;
            if (eat("(")) {
                v = sum();
                if (!eat(")")) throw new ArithmeticException();
            } else if (eat("√")) {
                return Math.sqrt(power());
            } else if (eat("0x")) {
                int start = i;
                while (i < s.length() && Character.digit(s.charAt(i), 16) >= 0) i++;
                return Long.parseLong(s.substring(start, i), 16);
            } else {
                for (String f : new String[]{"round", "sqrt", "min", "max", "abs", "log", "ln", "sin", "cos", "tan"}) {
                    if (eat(f + "(")) return call(f);
                }
                if (eat("pi")) return Math.PI;
                if (eat("e")) return Math.E;
                int start = i;
                while (i < s.length() && (Character.isDigit(s.charAt(i)) || s.charAt(i) == '.')) i++;
                v = Double.parseDouble(s.substring(start, i));
                if (eat("кк") || eat("млн")) v *= 1e6;
                else if (eat("тыс") || eat("к")) v *= 1e3;
            }
            if (eat("%")) {
                percent = true;
                v /= 100;
            }
            return v;
        }

        private double call(String f) {
            double v = sum();
            while (eat(";") || eat(",")) {
                double b = sum();
                if (f.equals("min")) v = Math.min(v, b);
                else if (f.equals("max")) v = Math.max(v, b);
                else throw new ArithmeticException();
            }
            if (!eat(")")) throw new ArithmeticException();
            double angle = flag("calc_degrees", true) ? Math.toRadians(v) : v;
            switch (f) {
                case "round": return Math.round(v);
                case "sqrt": return Math.sqrt(v);
                case "abs": return Math.abs(v);
                case "log": return Math.log10(v);
                case "ln": return Math.log(v);
                case "sin": return Math.sin(angle);
                case "cos": return Math.cos(angle);
                case "tan": return Math.tan(angle);
                default: return v;
            }
        }
    }

    // ---- units and durations ----

    // names, group, size in the base unit, label
    private static final String[][] UNITS = {
            {"мм", "len", "0.001", "мм"}, {"см", "len", "0.01", "см"}, {"м|метров|метра", "len", "1", "м"},
            {"км", "len", "1000", "км"}, {"миль|мили|миля|mi", "len", "1609.344", "mi"},
            {"фут|фута|футов|ft", "len", "0.3048", "ft"}, {"дюйм|дюйма|дюймов|дюймах|inch", "len", "0.0254", "in"},
            {"г|грамм|граммов", "mass", "0.001", "г"}, {"кг", "mass", "1", "кг"}, {"т|тонн", "mass", "1000", "т"},
            {"фунт|фунта|фунтов|фунтах|lb|lbs", "mass", "0.45359237", "lb"}, {"унций|унции|oz", "mass", "0.028349523", "oz"},
            {"км/ч", "speed", "0.277777778", "км/ч"}, {"mph", "speed", "0.44704", "mph"}, {"м/с", "speed", "1", "м/с"}};

    private static String[] unit(String name) {
        for (String[] u : UNITS) if (name.matches(u[0])) return u;
        return null;
    }

    private static String units(String line) {
        Matcher temp = Pattern.compile("(-?[\\d.]+) *°? *([fc])").matcher(line);
        if (temp.matches() && line.contains("°")) {
            double v = Double.parseDouble(temp.group(1));
            return temp.group(2).equals("f") ? number((v - 32) * 5 / 9, 2) + " °C" : number(v * 9 / 5 + 32, 2) + " °F";
        }
        if (line.matches("(\\d+ *(ч|мин)[ +]*)+")) {
            Matcher part = Pattern.compile("(\\d+) *(ч|мин)").matcher(line);
            long minutes = 0;
            while (part.find()) minutes += Long.parseLong(part.group(1)) * (part.group(2).equals("ч") ? 60 : 1);
            long d = minutes / 1440, h = minutes / 60 % 24, m = minutes % 60;
            return ((d > 0 ? d + " д " : "") + (h > 0 ? h + " ч " : "") + (m > 0 ? m + " мин" : "")).trim();
        }
        Matcher match = Pattern.compile("(-?[\\d.]+) *([^\\d ]+)(?: в ([^ ]+))?").matcher(line);
        if (!match.matches()) return null;
        String[] from = unit(match.group(2));
        if (from == null) return null;
        String target = match.group(3);
        if (target == null) {
            // foreign units go to metric, metric ones to something handier
            String label = from[3];
            target = label.equals("mi") ? "км" : label.equals("ft") ? "м" : label.equals("in") ? "см"
                    : label.equals("lb") ? "кг" : label.equals("oz") ? "г" : label.equals("mph") ? "км/ч"
                    : label.equals("м") ? "км" : label.equals("см") ? "м" : label.equals("г") ? "кг" : null;
            if (label.equals("км") && miles()) target = "mi";
            if (target == null) return null;
        }
        String[] to = unit(target);
        if (to == null || !to[1].equals(from[1])) return null;
        return number(Double.parseDouble(match.group(1)) * Double.parseDouble(from[2]) / Double.parseDouble(to[2]), 2) + " " + to[3];
    }

    // ---- time zones ----

    private static TimeZone zone(String name) {
        String[][] zones = {{"utc|gmt", "UTC"}, {"мск|москв[аеуы]", "Europe/Moscow"}, {"токио", "Asia/Tokyo"},
                {"нью-йорке?", "America/New_York"}, {"лондоне?", "Europe/London"}, {"берлине?", "Europe/Berlin"},
                {"париже?", "Europe/Paris"}, {"киеве?", "Europe/Kyiv"}, {"минске?", "Europe/Minsk"},
                {"алматы|астане|астана", "Asia/Almaty"}, {"дубай|дубае", "Asia/Dubai"}, {"пекине?", "Asia/Shanghai"},
                {"екатеринбурге?", "Asia/Yekaterinburg"}, {"новосибирске?", "Asia/Novosibirsk"},
                {"владивостоке?", "Asia/Vladivostok"}, {"лос-анджелесе?", "America/Los_Angeles"}};
        for (String[] z : zones) if (name.matches(z[0])) return TimeZone.getTimeZone(z[1]);
        return null;
    }

    private static String clock(Calendar at, TimeZone zone) {
        Calendar out = Calendar.getInstance(zone);
        out.setTimeInMillis(at.getTimeInMillis());
        return String.format(Locale.US, "%02d:%02d", out.get(Calendar.HOUR_OF_DAY), out.get(Calendar.MINUTE));
    }

    private static String time(String line) {
        if (line.startsWith("сейчас в ")) {
            TimeZone z = zone(line.substring(9));
            return z == null ? null : clock(Calendar.getInstance(), z);
        }
        Matcher m = Pattern.compile("([01]?\\d|2[0-3]):([0-5]\\d) (в )?(.+)").matcher(line);
        if (!m.matches()) return null;
        TimeZone other = zone(m.group(4));
        if (other == null) return null;
        boolean there = m.group(3) != null;
        Calendar at = Calendar.getInstance(there ? TimeZone.getDefault() : other);
        at.set(Calendar.HOUR_OF_DAY, Integer.parseInt(m.group(1)));
        at.set(Calendar.MINUTE, Integer.parseInt(m.group(2)));
        return clock(at, there ? other : TimeZone.getDefault());
    }

    // ---- currencies ----

    private static String code(String name) {
        String[][] names = {{"\\$|usd|доллар(а|ов|ы|ах)?|бакс(ов|а)?", "USD"}, {"€|eur|евро", "EUR"},
                {"₽|rub|руб(ль|ля|лей|ли|лях)?|р", "RUB"}, {"₴|uah|гривен|гривны|гривна|гривнах|грн", "UAH"},
                {"₸|kzt|тенге", "KZT"}, {"byn", "BYN"}, {"£|gbp|фунт(а|ов)? стерлингов", "GBP"},
                {"¥|cny|юань|юаня|юаней|юанях", "CNY"}};
        for (String[] n : names) if (name.matches(n[0])) return n[1];
        return null;
    }

    private static boolean money(String line, Result done) {
        Matcher m = Pattern.compile("(\\$|€|£)? *([\\d.]+) *(кк|к|тыс|млн)? *([^\\d ]+(?: стерлингов)?)?(?: в ([^ ]+))?").matcher(line);
        if (!m.matches()) return false;
        String symbol = m.group(1) != null ? m.group(1) : m.group(4);
        String from = symbol == null ? null : code(symbol);
        if (from == null) return false;
        String chosen = MataPlugins.prefs().getString("calc_currency", "Авто");
        if (chosen.equals("Авто")) {
            try {
                chosen = java.util.Currency.getInstance(Locale.getDefault()).getCurrencyCode();
            } catch (Exception e) {
                chosen = "RUB";
            }
        }
        final String to = m.group(5) != null ? code(m.group(5)) : chosen;
        if (to == null || to.equals(from)) return false;
        String k = m.group(3);
        final double amount = Double.parseDouble(m.group(2))
                * (k == null ? 1 : k.equals("кк") || k.equals("млн") ? 1e6 : 1e3);
        new Thread(() -> {
            try {
                JSONObject table = rates();
                done.done(number(amount / table.getDouble(from) * table.getDouble(to), 2) + " " + to);
            } catch (Exception e) {
                FileLog.e(e);
            }
        }).start();
        return true;
    }

    private static synchronized JSONObject rates() throws Exception {
        if (rates != null && System.currentTimeMillis() - ratesTime < 6 * 3600_000L) return rates;
        HttpURLConnection c = (HttpURLConnection) new URL("https://open.er-api.com/v6/latest/USD").openConnection();
        c.setConnectTimeout(10000);
        c.setReadTimeout(10000);
        try (BufferedReader in = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"))) {
            StringBuilder text = new StringBuilder();
            for (String part; (part = in.readLine()) != null; ) text.append(part);
            rates = new JSONObject(text.toString()).getJSONObject("rates");
            ratesTime = System.currentTimeMillis();
            return rates;
        } finally {
            c.disconnect();
        }
    }
}
'''
