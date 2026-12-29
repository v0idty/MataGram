"""Молоток разработчика не только в группах: список чатов, поиск, участники, шапка чата, профиль."""

NAME_METHOD = """
    /** The name with the developer hammer after it, for screens that draw plain text. */
    public static CharSequence name(CharSequence text, long userId) {
        Context context = ApplicationLoader.applicationContext;
        if (text == null || context == null || userId <= 0) return text;
        loadCache(context);
        refresh(context);
        if (!developers.contains(userId)) return text;
        Drawable hammer = context.getDrawable(org.telegram.messenger.R.drawable.ic_badge_dev);
        if (hammer == null) return text;
        hammer = hammer.mutate();
        hammer.setBounds(0, 0, org.telegram.messenger.AndroidUtilities.dp(16), org.telegram.messenger.AndroidUtilities.dp(16));
        android.text.SpannableStringBuilder result = new android.text.SpannableStringBuilder(text).append("  ");
        result.setSpan(new android.text.style.ImageSpan(hammer, android.text.style.ImageSpan.ALIGN_BOTTOM),
                result.length() - 1, result.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return result;
    }
}
"""

BADGE = "org.telegram.ui.MaterialGramBadges.name("


def patch(upstream, read_text, write_text, replace_once, fail):
    ui = upstream / "TMessagesProj" / "src" / "main" / "java" / "org" / "telegram" / "ui"

    def edit(path, old, new, what):
        write_text(path, replace_once(read_text(path), old, new, what))

    badges = ui / "MaterialGramBadges.java"
    code = read_text(badges).rstrip()
    write_text(badges, code[:code.rfind("}")] + NAME_METHOD)

    # chat list
    dialog = ui / "Cells" / "DialogCell.java"
    edit(dialog, "nameString = AndroidUtilities.escape(UserObject.getUserName(user));",
         "nameString = " + BADGE + "AndroidUtilities.escape(UserObject.getUserName(user)), user.id);",
         "the chat list badge")
    text = read_text(dialog)
    write_text(dialog, text.replace("((String) nameString).replace(", "nameString.toString().replace("))

    # search results and contacts
    edit(ui / "Cells" / "ProfileSearchCell.java", "nameString = AndroidUtilities.replaceNewLines(nameString);\n",
         "nameString = AndroidUtilities.replaceNewLines(nameString);\n"
         "        if (user != null) nameString = " + BADGE + "nameString, user.id);\n",
         "the search badge")

    # member lists
    edit(ui / "Cells" / "UserCell.java",
         "                } catch (Exception ignore) {}\n            }\n            nameTextView.setText(name);\n        }\n        long botVerificationIcon",
         "                } catch (Exception ignore) {}\n            }\n"
         "            if (currentUser != null) name = " + BADGE + "name, currentUser.id);\n"
         "            nameTextView.setText(name);\n        }\n        long botVerificationIcon",
         "the member badge")

    # private chat header
    chat = ui / "ChatActivity.java"
    old = "AndroidUtilities.removeRTL(AndroidUtilities.removeDiacritics(UserObject.getUserName(currentUser)))"
    text = read_text(chat)
    if old not in text:
        fail("The chat header badge anchor was not found.")
    write_text(chat, text.replace(old, BADGE + old + ", currentUser.id)"))

    # profile
    edit(ui / "ProfileActivity.java", "CharSequence newString = UserObject.getUserName(user);",
         "CharSequence newString = " + BADGE + "UserObject.getUserName(user), user.id);",
         "the profile badge")
    print("MataGram developer badge was added to more screens.")
    import mata_loading
    mata_loading.patch(upstream, read_text, write_text, replace_once, fail)
    import mata_users
    mata_users.patch(upstream, read_text, write_text, replace_once, fail)
