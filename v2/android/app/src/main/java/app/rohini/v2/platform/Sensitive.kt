package app.rohini.v2.platform

import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PersistableBundle
import java.io.File

/** Copies text marked as sensitive (hidden from keyboard clipboard history / previews) and clears it after a delay. */
fun copySensitive(context: Context, label: String, text: String, clearAfterMs: Long = 60_000) {
    val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    val clip = ClipData.newPlainText(label, text)
    clip.description.extras = PersistableBundle().apply {
        // ClipDescription.EXTRA_IS_SENSITIVE exists from API 33; the same key is harmless on older versions
        putBoolean(if (Build.VERSION.SDK_INT >= 33) ClipDescription.EXTRA_IS_SENSITIVE else "android.content.extra.IS_SENSITIVE", true)
    }
    cm.setPrimaryClip(clip)
    Handler(Looper.getMainLooper()).postDelayed({
        // only clear if it is still our text (the person may have copied something else since)
        val cur = cm.primaryClip?.getItemAt(0)?.text?.toString()
        if (cur == text) {
            if (Build.VERSION.SDK_INT >= 28) cm.clearPrimaryClip() else cm.setPrimaryClip(ClipData.newPlainText("", ""))
        }
    }, clearAfterMs)
}

/** Camera captures live in the app-private files dir (excluded from backup) and are removed as soon as they are used. */
object Captures {
    fun dir(context: Context): File = File(context.filesDir, "captures").apply { mkdirs() }
    fun clear(context: Context) { File(context.filesDir, "captures").deleteRecursively(); File(context.cacheDir, "captures").deleteRecursively() }
}
