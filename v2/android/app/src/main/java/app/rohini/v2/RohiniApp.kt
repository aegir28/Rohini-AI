package app.rohini.v2

import android.app.Application
import app.rohini.v2.data.api.HttpRohiniApi
import app.rohini.v2.data.api.defaultHttpClient
import app.rohini.v2.data.auth.SessionManager
import app.rohini.v2.data.auth.SupabaseAuth
import app.rohini.v2.data.crypto.AesGcmAead
import app.rohini.v2.data.crypto.KeystoreKey
import app.rohini.v2.data.crypto.SecureCache
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.local.SettingsStore
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.domain.FixedTexts
import app.rohini.v2.domain.UrgentTracker
import app.rohini.v2.platform.ActivityHolder
import app.rohini.v2.platform.Captures
import app.rohini.v2.platform.AndroidConnectivity
import app.rohini.v2.platform.CredentialGoogleSource
import app.rohini.v2.platform.SharedPrefsAdapter
import kotlinx.coroutines.flow.MutableStateFlow
import java.io.File

/** Hand-wired dependencies (no DI framework). Cached case data lives in noBackupFilesDir, AES-GCM encrypted. */
class AppGraph(app: Application) {
    val settings = SettingsStore(SharedPrefsAdapter(app.getSharedPreferences("settings", android.content.Context.MODE_PRIVATE)))
    val cache = SecureCache(File(app.noBackupFilesDir, "secure"), AesGcmAead({ KeystoreKey.get() })) { runCatching { KeystoreKey.delete() } }
    val local = LocalState(cache)
    val fixedTexts: FixedTexts = app.assets.open("fixed_texts.json").bufferedReader().use { FixedTexts.parse(it.readText()) }
    val urgent = UrgentTracker(local, fixedTexts)
    private val http = defaultHttpClient()
    val session = SessionManager(local, SupabaseAuth(BuildConfig.SUPABASE_URL, BuildConfig.SUPABASE_ANON_KEY, http), onSignedOut = { urgent.clear(); Captures.clear(app) })
    val api = HttpRohiniApi(BuildConfig.API_BASE_URL, session, http, allowCleartext = BuildConfig.DEBUG)
    val repo = CaseRepository(api, local, urgent, onWipe = { Captures.clear(app) })
    val connectivity = AndroidConnectivity(app)
    val activity = ActivityHolder()
    val googleSource = CredentialGoogleSource { activity.get() }

    /** Mirrors the "block screenshots" setting so the Activity can apply FLAG_SECURE at once. */
    val secure = MutableStateFlow(settings.flagSecure)
}

class RohiniApp : Application() {
    lateinit var graph: AppGraph
        private set

    override fun onCreate() {
        super.onCreate()
        graph = AppGraph(this)
        // photos taken for upload are already streamed to the server; do not leave copies in the cache folder
        Captures.clear(this)
    }
}
