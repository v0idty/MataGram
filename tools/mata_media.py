"""Раздел «Чаты»: фото и видео (HD, перемотка, качество, свайп в окошко, громкость, автопауза)."""

HELPER = r'''package org.telegram.ui;

import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;

import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.MediaController;
import org.telegram.messenger.MessageObject;
import org.telegram.ui.Components.VideoPlayer;

import java.util.ArrayList;

public final class MataMedia {
    private static final int[] SECONDS = {5, 10, 15, 30};

    private MataMedia() {
    }

    private static SharedPreferences prefs() {
        return ApplicationLoader.applicationContext.getSharedPreferences("mata_media", Context.MODE_PRIVATE);
    }

    public static int seconds() {
        return prefs().getInt("seek", 10);
    }

    public static void chooseSeconds(Context context, Runnable done) {
        final CharSequence[] names = new CharSequence[SECONDS.length];
        for (int i = 0; i < names.length; i++) names[i] = SECONDS[i] + " сек.";
        new AlertDialog.Builder(context).setTitle("Перемотка двойным нажатием").setItems(names, (dialog, which) -> {
            prefs().edit().putInt("seek", SECONDS[which]).apply();
            done.run();
        }).show();
    }

    /** A quality picked by hand in the player still wins. */
    public static VideoPlayer.Quality quality(ArrayList<VideoPlayer.Quality> all, VideoPlayer.Quality saved) {
        if (saved != null || all == null || !MaterialGramSettings.flag("video_original")) return saved;
        for (VideoPlayer.Quality quality : all) {
            if (quality.original) return quality;
        }
        return null;
    }

    public static void autoPause() {
        final MessageObject playing = MediaController.getInstance().getPlayingMessageObject();
        if (playing == null) return;
        if (playing.isVoice() && MaterialGramSettings.flag("pause_voice")
                || playing.isRoundVideo() && MaterialGramSettings.flag("pause_round")) {
            MediaController.getInstance().pauseMessage(playing);
        }
    }
}
'''

# row, key, title, subtitle, checked when the flag is set
TOGGLES = (
    ("PHOTO_HD", "photo_hd", "Всегда отправлять в HD", "Фото уходят в высоком качестве", True),
    ("VIDEO_ORIGINAL", "video_original", "Предпочитать исходное качество", "Если у видео есть оригинал", True),
    ("VIDEO_PIP", "video_swipe_pip", "Картинка-в-картинке по свайпу", "Свайп видео вниз открывает окошко", True),
    ("VOLUME_UNMUTE", "volume_no_unmute", "Звук кнопками громкости", "Кнопка громкости включает звук видео", False),
    ("PAUSE_VOICE", "pause_voice", "Автопауза голосовых", "При блокировке и сворачивании", True),
    ("PAUSE_ROUND", "pause_round", "Автопауза кружков", "При блокировке и сворачивании", True),
)


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = java / "ui"
    write_text(ui / "MataMedia.java", HELPER)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    edit(java / "messenger" / "MediaController.java",
         "            if (highQuality == null)\n                return SharedConfig.photoHighQualityDefault;\n",
         "            if (highQuality == null)\n                return SharedConfig.photoHighQualityDefault || org.telegram.ui.MaterialGramSettings.flag(\"photo_hd\");\n",
         "HD photos")

    viewer = ui / "PhotoViewer.java"
    edit(viewer, "current += 10000;", "current += MataMedia.seconds() * 1000L;", "seek forward")
    edit(viewer, "current -= 10000;", "current -= MataMedia.seconds() * 1000L;", "seek back")
    edit(viewer, "current < -9000", "current < -(MataMedia.seconds() * 1000L - 1000)", "seek limit")
    edit(viewer, "VideoPlayer.getSavedQuality(videoUrises, currentMessageObject));",
         "MataMedia.quality(videoUrises, VideoPlayer.getSavedQuality(videoUrises, currentMessageObject)));",
         "original quality")
    edit(viewer,
         "                if (Math.abs(dragY - ev.getY()) > getContainerViewHeight() / 6.0f) {\n                    closePhoto(true, false);\n",
         "                if (Math.abs(dragY - ev.getY()) > getContainerViewHeight() / 6.0f) {\n"
         "                    if (isCurrentVideo && videoPlayer != null && ev.getY() > dragY && MaterialGramSettings.flag(\"video_swipe_pip\")) {\n"
         "                        animateTo(1, 0, 0, false);\n"
         "                        switchToPip();\n"
         "                    } else {\n"
         "                        closePhoto(true, false);\n"
         "                    }\n",
         "swipe to picture in picture")

    launch = ui / "LaunchActivity.java"
    text = read_text(launch)
    old = "((ChatActivity) fragment).maybePlayVisibleVideo()"
    if old not in text:
        fail("Volume key anchor not found")
    write_text(launch, text.replace(old, "!MaterialGramSettings.flag(\"volume_no_unmute\") && " + old))
    edit(launch, "        isResumed = false;\n        WidgetMedia.onAppPaused(true);\n",
         "        isResumed = false;\n        MataMedia.autoPause();\n        WidgetMedia.onAppPaused(true);\n",
         "auto pause")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def once(old, new):
        nonlocal text
        text = replace_once(text, old, new, "the media options: " + old.strip())

    ids = "".join("    private static final int ROW_%s = %d;\n" % (t[0], 200 + i) for i, t in enumerate(TOGGLES))
    once("    private static final int ROW_NAV_HEADER = 10;\n",
         "    private static final int ROW_NAV_HEADER = 10;\n" + ids
         + "    private static final int ROW_MEDIA_HEADER = 210;\n"
         "    private static final int ROW_SEEK = 211;\n"
         "    private static final int TYPE_SEEK = 22;\n")
    once("            rows.add(ROW_INPUT_INFO);\n",
         "            rows.add(ROW_MEDIA_HEADER);\n"
         "            rows.add(ROW_SEEK);\n"
         + "".join("            rows.add(ROW_%s);\n" % t[0] for t in TOGGLES)
         + "            rows.add(ROW_INPUT_INFO);\n")
    once("        } else if (id == ROW_CAT_APPEARANCE) {\n",
         "        } else if (id == ROW_SEEK) {\n"
         "            MataMedia.chooseSeconds(getParentActivity(), () -> adapter.notifyDataSetChanged());\n"
         + "".join("        } else if (id == ROW_%s) {\n"
                   "            MaterialGramSettings.toggleFlag(\"%s\");\n"
                   "            adapter.notifyItemChanged(position);\n" % (t[0], t[1]) for t in TOGGLES)
         + "        } else if (id == ROW_CAT_APPEARANCE) {\n")
    once("            } else if (viewType == TYPE_M3) {\n",
         "            } else if (viewType == TYPE_SEEK) {\n"
         "                view = new org.telegram.ui.Cells.TextSettingsCell(context);\n"
         "                view.setBackgroundColor(Theme.getColor(Theme.key_windowBackgroundWhite));\n"
         "            } else if (viewType == TYPE_M3) {\n")
    once("                case ROW_CATEGORIES_HEADER: header(",
         "                case ROW_MEDIA_HEADER: ((HeaderCell) holder.itemView).setText(\"Фото и видео\"); break;\n"
         "                case ROW_SEEK: ((org.telegram.ui.Cells.TextSettingsCell) holder.itemView).setTextAndValue(\"Перемотка двойным нажатием\", MataMedia.seconds() + \" сек.\", true); break;\n"
         "                case ROW_CATEGORIES_HEADER: header(")
    once("                case ROW_HUB: return TYPE_HUB;\n",
         "                case ROW_MEDIA_HEADER: return TYPE_HEADER;\n"
         "                case ROW_SEEK: return TYPE_SEEK;\n"
         + "".join("                case ROW_%s:\n" % t[0] for t in TOGGLES)
         + "                    return TYPE_TOGGLE;\n"
         "                case ROW_HUB: return TYPE_HUB;\n")
    once("                case ROW_HIDE_STORIES: toggle(",
         "".join("                case ROW_%s: toggle(holder, position, R.string.Mata_%s, R.string.Mata_%s_sub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, %sMaterialGramSettings.flag(\"%s\")); break;\n"
                 % (t[0], t[1], t[1], "" if t[4] else "!", t[1]) for t in TOGGLES)
         + "                case ROW_HIDE_STORIES: toggle(")
    start = "return (id >= ROW_M3_GROUP && id <= ROW_M3_LAST)"
    if start not in text:
        fail("Settings screen anchor not found: " + start)
    text = text.replace(start, start + " || id == ROW_SEEK || " + " || ".join("id == ROW_%s" % t[0] for t in TOGGLES))
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    entries = "".join('    <string name="Mata_%s">%s</string>\n    <string name="Mata_%s_sub">%s</string>\n' % (t[1], t[2], t[1], t[3]) for t in TOGGLES)
    edit(strings, "</resources>", entries + "</resources>", "media option strings")
    print("MataGram media options were applied.")
