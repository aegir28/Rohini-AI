package app.rohini.v2.platform

import android.app.Activity
import android.content.ContentResolver
import android.content.Context
import android.content.SharedPreferences
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.Uri
import android.provider.OpenableColumns
import androidx.core.content.edit
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialException
import app.rohini.v2.BuildConfig
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.local.SimplePrefs
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.vm.GoogleIdTokenSource
import app.rohini.v2.vm.PickedFile
import com.google.android.libraries.identity.googleid.GetGoogleIdOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.lang.ref.WeakReference

class SharedPrefsAdapter(private val sp: SharedPreferences) : SimplePrefs {
    override fun getString(key: String): String? = sp.getString(key, null)
    override fun putString(key: String, value: String?) = sp.edit { if (value == null) remove(key) else putString(key, value) }
    override fun getBoolean(key: String, default: Boolean) = sp.getBoolean(key, default)
    override fun putBoolean(key: String, value: Boolean) = sp.edit { putBoolean(key, value) }
}

class AndroidConnectivity(context: Context) : Connectivity {
    private val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    private val _online = MutableStateFlow(isOnlineNow())
    override val online: StateFlow<Boolean> get() = _online

    private fun isOnlineNow(): Boolean {
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    init {
        cm.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) { _online.value = true }
            override fun onLost(network: Network) { _online.value = isOnlineNow() }
        })
    }
}

/** Google sign-in through Credential Manager. Needs the current Activity; the server client ID comes from BuildConfig. */
class CredentialGoogleSource(private val activity: () -> Activity?) : GoogleIdTokenSource {
    override suspend fun getIdToken(): String {
        val act = activity() ?: throw ApiException(AppError(ErrorCode.UNKNOWN))
        if (BuildConfig.GOOGLE_SERVER_CLIENT_ID.isBlank()) throw ApiException(AppError(ErrorCode.UNKNOWN))
        val option = GetGoogleIdOption.Builder()
            .setServerClientId(BuildConfig.GOOGLE_SERVER_CLIENT_ID)
            .setFilterByAuthorizedAccounts(false)
            .build()
        val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
        try {
            val cred = CredentialManager.create(act).getCredential(act, request).credential
            if (cred is CustomCredential && cred.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                return GoogleIdTokenCredential.createFrom(cred.data).idToken
            }
        } catch (e: GetCredentialException) {
            throw ApiException(AppError(ErrorCode.UNKNOWN), e)
        }
        throw ApiException(AppError(ErrorCode.UNKNOWN))
    }
}

/** Reads name/size/mime of a content Uri and wraps it as a [PickedFile] (bytes are streamed at upload time). */
fun pickedFileFrom(resolver: ContentResolver, uri: Uri): PickedFile? {
    var name = "file"
    var size = -1L
    resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { c ->
        if (c.moveToFirst()) {
            c.getColumnIndex(OpenableColumns.DISPLAY_NAME).takeIf { it >= 0 }?.let { name = c.getString(it) ?: name }
            c.getColumnIndex(OpenableColumns.SIZE).takeIf { it >= 0 }?.let { if (!c.isNull(it)) size = c.getLong(it) }
        }
    }
    if (size < 0) size = try { resolver.openAssetFileDescriptor(uri, "r")?.use { it.length } ?: -1L } catch (e: Exception) { -1L }
    if (size < 0) return null
    val mime = resolver.getType(uri)
    return PickedFile(name, mime, size) { resolver.openInputStream(uri) ?: throw java.io.IOException("cannot open") }
}

class ActivityHolder {
    private var ref: WeakReference<Activity>? = null
    fun set(a: Activity?) { ref = a?.let { WeakReference(it) } }
    fun get(): Activity? = ref?.get()
}
