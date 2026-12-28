# tap on a downloaded file: a sheet like the plugin one, with "save to Downloads" and "open"
SHEET = r'''package org.telegram.ui;

import android.app.Activity;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.MediaController;
import org.telegram.ui.ActionBar.BottomSheet;
import org.telegram.ui.ActionBar.Theme;
import java.io.File;

public final class MataFileSheet {
    private static boolean passThrough;

    private static TextView text(Activity activity, String value, int size, int color) {
        TextView view = new TextView(activity);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(Theme.getColor(color));
        view.setGravity(Gravity.CENTER);
        view.setPadding(AndroidUtilities.dp(20), AndroidUtilities.dp(8), AndroidUtilities.dp(20), AndroidUtilities.dp(8));
        return view;
    }

    private static TextView button(Activity activity, LinearLayout box, String label) {
        TextView view = text(activity, label, 16, Theme.key_featuredStickers_buttonText);
        view.setBackground(Theme.createSimpleSelectorRoundRectDrawable(AndroidUtilities.dp(24),
                Theme.getColor(Theme.key_featuredStickers_addButton), Theme.getColor(Theme.key_featuredStickers_addButtonPressed)));
        view.setPadding(0, AndroidUtilities.dp(14), 0, AndroidUtilities.dp(14));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(AndroidUtilities.dp(16), AndroidUtilities.dp(4), AndroidUtilities.dp(16), AndroidUtilities.dp(8));
        box.addView(view, params);
        return view;
    }

    /** Returns true when the sheet was shown; open runs Telegram's own opener. */
    public static boolean show(Activity activity, File file, String fileName, Runnable open) {
        if (passThrough || activity == null || fileName == null || fileName.isEmpty()) return false;
        LinearLayout box = new LinearLayout(activity);
        box.setOrientation(LinearLayout.VERTICAL);
        box.addView(text(activity, fileName, 18, Theme.key_dialogTextBlack));
        box.addView(text(activity, AndroidUtilities.formatFileSize(file.length()), 14, Theme.key_dialogTextGray));
        TextView save = button(activity, box, "Скачать в «Загрузки»");
        TextView view = button(activity, box, "Открыть");

        BottomSheet.Builder builder = new BottomSheet.Builder(activity);
        builder.setCustomView(box);
        BottomSheet sheet = builder.create();
        save.setOnClickListener(v -> {
            sheet.dismiss();
            MediaController.saveFile(file.getAbsolutePath(), activity, 2, fileName, null,
                    uri -> Toast.makeText(activity, "Сохранено в «Загрузки»", Toast.LENGTH_SHORT).show());
        });
        view.setOnClickListener(v -> {
            sheet.dismiss();
            passThrough = true;
            try {
                open.run();
            } finally {
                passThrough = false;
            }
        });
        sheet.show();
        return true;
    }
}
'''

PLUGIN_LINE = "            if (org.telegram.ui.MataPluginInstall.show(activity, f, fileName)) return true;\n"


def add_file_sheet(library, read_text, write_text, replace_once):
    java = library / "src" / "main" / "java" / "org" / "telegram"
    write_text(java / "ui" / "MataFileSheet.java", SHEET)
    utilities = java / "messenger" / "AndroidUtilities.java"
    # files from protected chats (restrict) keep Telegram's own behaviour
    hook = ("            if (!restrict && org.telegram.ui.MataFileSheet.show(activity, f, fileName, () -> {\n"
            "                try {\n"
            "                    openForView(f, fileName, mimeType, activity, resourcesProvider, restrict);\n"
            "                } catch (Exception e) {\n"
            "                    FileLog.e(e);\n"
            "                }\n"
            "            })) return true;\n")
    write_text(utilities, replace_once(read_text(utilities), PLUGIN_LINE, PLUGIN_LINE + hook, "the file sheet"))
