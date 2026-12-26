"""Заставка при запуске: самолётик MataGram на зелёном вместо значка Telegram."""
import re

PLANE = ("M260,433L668,292C674,290 679,290 685,290C714,290 737,314 737,343C737,348 736.5,353 735,358"
         "L597,770C590,789 574,800 555,800C535,800 519,789 511,772C465,672 425,610 370,577"
         "C335,555 300,540 260,521C241,512 230,496 230,477C230,456 242,439 260,433Z")

# the group moves the plane to the middle: Android shows only the central circle of a splash icon
VECTOR = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:aapt="http://schemas.android.com/aapt"
    android:width="288dp"
    android:height="288dp"
    android:viewportWidth="1024"
    android:viewportHeight="1024">
    <group android:translateX="28.5" android:translateY="-33">
{path}
    </group>
</vector>
"""

FLAT = """        <path android:fillColor="#F2FBF7" android:pathData="%s" />""" % PLANE

GRADIENT = """        <path android:pathData="%s">
            <aapt:attr name="android:fillColor">
                <gradient android:type="linear" android:startX="512" android:startY="290" android:endX="512" android:endY="800"
                    android:startColor="#FFFDFFFE" android:endColor="#FFB3E6CE" />
            </aapt:attr>
        </path>""" % PLANE


def patch(upstream, read_text, write_text, replace_once, fail):
    res = upstream / "TMessagesProj" / "src" / "main" / "res"
    # gradients in vectors need Android 7, older phones get a flat plane
    for folder, path in (("drawable", FLAT), ("drawable-v24", GRADIENT)):
        (res / folder).mkdir(exist_ok=True)
        write_text(res / folder / "mata_splash.xml", VECTOR.format(path=path))

    for folder in ("values-v31", "values-night"):
        styles = res / folder / "styles.xml"
        text = replace_once(read_text(styles),
                            '<item name="android:windowSplashScreenAnimatedIcon">@drawable/tg_splash_320</item>',
                            '<item name="android:windowSplashScreenAnimatedIcon">@drawable/mata_splash</item>',
                            "the splash icon in " + folder)
        text, found = re.subn(r'(<item name="android:windowSplashScreenBackground">)[^<]*(</item>)', r'\g<1>#10B574\2', text)
        if found != 1:
            fail("Splash background not found in " + folder)
        write_text(styles, text)
    print("MataGram splash screen was applied.")
