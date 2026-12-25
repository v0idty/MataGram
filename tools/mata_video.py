"""Видеообои в чатах: своё видео по кругу, без звука."""

WALLPAPER = r'''package org.telegram.ui;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Matrix;
import android.graphics.SurfaceTexture;
import android.media.MediaPlayer;
import android.net.Uri;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.Toast;
import org.telegram.messenger.AndroidUtilities;
import org.telegram.messenger.ApplicationLoader;
import org.telegram.messenger.FileLog;
import org.telegram.messenger.Utilities;
import org.telegram.ui.ActionBar.BaseFragment;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;

public final class MataVideoWallpaper extends TextureView implements TextureView.SurfaceTextureListener {
    public static final int PICK = 7412;
    private static final String TAG = "mata_video";
    private MediaPlayer player;
    private Surface surface;
    private View background;

    public static File file() {
        return new File(ApplicationLoader.applicationContext.getFilesDir(), "mata_wallpaper.video");
    }

    public static void pick(BaseFragment fragment) {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("video/*");
        fragment.startActivityForResult(intent, PICK);
    }

    public static void save(Intent data, Runnable done) {
        final Uri uri = data == null ? null : data.getData();
        if (uri == null) return;
        Utilities.globalQueue.postRunnable(() -> {
            String error = null;
            File temp = new File(file().getPath() + ".tmp");
            try (InputStream in = ApplicationLoader.applicationContext.getContentResolver().openInputStream(uri);
                 FileOutputStream out = new FileOutputStream(temp)) {
                byte[] buffer = new byte[65536];
                long total = 0;
                int read;
                while ((read = in.read(buffer)) > 0) {
                    total += read;
                    if (total > 50 * 1024 * 1024) throw new Exception("видео больше 50 МБ");
                    out.write(buffer, 0, read);
                }
                // big videos are what makes weak phones lag: allow up to 720p
                android.media.MediaMetadataRetriever info = new android.media.MediaMetadataRetriever();
                try {
                    info.setDataSource(temp.getPath());
                    int w = Integer.parseInt(info.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH));
                    int h = Integer.parseInt(info.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT));
                    if (Math.min(w, h) > 720 || Math.max(w, h) > 1600) throw new Exception("видео больше 720p, уменьши разрешение");
                } finally {
                    info.release();
                }
                if (!temp.renameTo(file())) throw new Exception("не удалось сохранить");
            } catch (Exception e) {
                FileLog.e(e);
                temp.delete();
                error = e.getMessage();
            }
            final String result = error == null ? "Видеообои установлены" : "Ошибка: " + error;
            AndroidUtilities.runOnUIThread(() -> {
                Toast.makeText(ApplicationLoader.applicationContext, result, Toast.LENGTH_LONG).show();
                done.run();
            });
        });
    }

    // puts the video above the static wallpaper and under the messages
    public static void attach(FrameLayout parent, View background) {
        if (!file().exists() || parent.findViewWithTag(TAG) != null) return;
        // no video in battery saver: the static wallpaper stays
        android.os.PowerManager power = (android.os.PowerManager) parent.getContext().getSystemService(Context.POWER_SERVICE);
        if (power != null && power.isPowerSaveMode()) return;
        MataVideoWallpaper video = new MataVideoWallpaper(parent.getContext());
        video.background = background;
        video.setTag(TAG);
        parent.addView(video, parent.indexOfChild(background) + 1, new FrameLayout.LayoutParams(-1, -1));
    }

    private MataVideoWallpaper(Context context) {
        super(context);
        setSurfaceTextureListener(this);
    }

    @Override
    public void onSurfaceTextureAvailable(SurfaceTexture texture, int width, int height) {
        try {
            surface = new Surface(texture);
            player = new MediaPlayer();
            player.setDataSource(file().getPath());
            player.setSurface(surface);
            player.setLooping(true);
            player.setVolume(0, 0);
            player.setOnVideoSizeChangedListener((p, w, h) -> crop());
            player.setOnPreparedListener(MediaPlayer::start);
            player.prepareAsync();
        } catch (Exception e) {
            FileLog.e(e);
            release();
        }
    }

    // fill the screen without stretching the video
    private void crop() {
        if (player == null) return;
        float w = player.getVideoWidth(), h = player.getVideoHeight();
        if (w <= 0 || h <= 0 || getWidth() == 0 || getHeight() == 0) return;
        float scale = Math.max(getWidth() / w, getHeight() / h);
        Matrix matrix = new Matrix();
        matrix.setScale(w * scale / getWidth(), h * scale / getHeight(), getWidth() / 2f, getHeight() / 2f);
        setTransform(matrix);
    }

    @Override
    public void onSurfaceTextureSizeChanged(SurfaceTexture texture, int width, int height) {
        crop();
    }

    @Override
    public boolean onSurfaceTextureDestroyed(SurfaceTexture texture) {
        release();
        return true;
    }

    @Override
    public void onSurfaceTextureUpdated(SurfaceTexture texture) {
        // the video covers the screen, so the static wallpaper under it need not be drawn
        if (background != null && background.getVisibility() == VISIBLE) background.setVisibility(INVISIBLE);
    }

    @Override
    protected void onWindowVisibilityChanged(int visibility) {
        super.onWindowVisibilityChanged(visibility);
        if (player == null) return;
        try {
            if (visibility == VISIBLE) player.start();
            else player.pause();
        } catch (IllegalStateException e) {
            FileLog.e(e);
        }
    }

    private void release() {
        if (background != null) background.setVisibility(VISIBLE);
        final MediaPlayer old = player;
        final Surface oldSurface = surface;
        player = null;
        surface = null;
        // release() can block for a long time, so it must not freeze closing the chat
        Utilities.globalQueue.postRunnable(() -> {
            if (old != null) old.release();
            if (oldSurface != null) oldSurface.release();
        });
    }
}
'''


def patch(upstream, read_text, write_text, replace_once, fail):
    java = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram"
    ui = java / "ui"
    write_text(ui / "MataVideoWallpaper.java", WALLPAPER)

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    frame = ui / "Components" / "SizeNotifierFrameLayout.java"
    edit(frame,
         "        super.onAttachedToWindow();\n        attached = true;\n",
         "        super.onAttachedToWindow();\n        attached = true;\n"
         "        if (getClass().getName().startsWith(\"org.telegram.ui.ChatActivity$\")) {\n"
         "            post(() -> org.telegram.ui.MataVideoWallpaper.attach(this, backgroundView));\n"
         "        }\n",
         "the video wallpaper in chats")

    screen = ui / "MaterialGramSettingsActivity.java"
    text = read_text(screen)

    def every(old, new):
        nonlocal text
        if old not in text:
            fail("Settings screen anchor not found: " + old)
        text = text.replace(old, new)

    every("            rows.add(ROW_HIDE_GREETING);\n",
          "            rows.add(ROW_HIDE_GREETING);\n            rows.add(ROW_VIDEO_WALL);\n")
    every("    private static final int ROW_HIDE_GREETING = 134;\n",
          "    private static final int ROW_HIDE_GREETING = 134;\n    private static final int ROW_VIDEO_WALL = 135;\n")
    every("} else if (id == ROW_HIDE_GREETING) {\n",
          "} else if (id == ROW_VIDEO_WALL) {\n"
          "            if (MataVideoWallpaper.file().exists()) {\n"
          "                MataVideoWallpaper.file().delete();\n"
          "                adapter.notifyItemChanged(position);\n"
          "            } else {\n"
          "                MataVideoWallpaper.pick(this);\n"
          "            }\n"
          "        } else if (id == ROW_HIDE_GREETING) {\n")
    every("id == ROW_HIDE_GREETING ||", "id == ROW_HIDE_GREETING || id == ROW_VIDEO_WALL ||")
    every("case ROW_HIDE_GREETING:\n", "case ROW_HIDE_GREETING:\n                case ROW_VIDEO_WALL:\n")
    every("                case ROW_HIDE_STORIES: toggle(",
          "                case ROW_VIDEO_WALL: toggle(holder, position, R.string.MataVideoWall, R.string.MataVideoWallSub, R.drawable.mg_icon_chats, MaterialGramShapes.COOKIE, MataVideoWallpaper.file().exists()); break;\n"
          "                case ROW_HIDE_STORIES: toggle(")
    end = text.rstrip().rfind("}")
    text = text[:end] + """
    @Override
    public void onActivityResultFragment(int requestCode, int resultCode, android.content.Intent data) {
        if (requestCode == MataVideoWallpaper.PICK && resultCode == android.app.Activity.RESULT_OK) {
            MataVideoWallpaper.save(data, () -> {
                if (adapter != null) adapter.notifyDataSetChanged();
            });
        }
    }
}
"""
    write_text(screen, text)

    strings = upstream / "TMessagesProj" / "src" / "main" / "res" / "values" / "strings.xml"
    edit(strings, "</resources>",
         '    <string name="MataVideoWall">Видеообои</string>\n'
         '    <string name="MataVideoWallSub">Своё видео фоном чатов, до 720p и 50 МБ</string>\n</resources>',
         "video wallpaper strings")
    print("MataGram video wallpaper was applied.")
    import mata_player
    mata_player.patch(upstream, read_text, write_text, replace_once, fail)
