package app.rohini.v2.data.local

import app.rohini.v2.domain.AppLanguage

/** Non-sensitive app settings kept in plain preferences. Cleared fields: none (they hold no patient content). */
class SettingsStore(private val prefs: SimplePrefs) {
    /** Null until the person (or phone default) chose a language. */
    var language: AppLanguage?
        get() = prefs.getString(K_LANG)?.let { AppLanguage.fromWire(it) }
        set(v) = prefs.putString(K_LANG, v?.wire)

    var flagSecure: Boolean
        get() = prefs.getBoolean(K_SECURE, true) // default ON: no screenshots / recents thumbnails of medical content
        set(v) = prefs.putBoolean(K_SECURE, v)

    fun consentAccepted(userId: String): Boolean = prefs.getBoolean("$K_CONSENT$userId", false)
    fun acceptConsent(userId: String) = prefs.putBoolean("$K_CONSENT$userId", true)

    private companion object {
        const val K_LANG = "language"
        const val K_SECURE = "flag_secure"
        const val K_CONSENT = "consent_v1_"
    }
}
