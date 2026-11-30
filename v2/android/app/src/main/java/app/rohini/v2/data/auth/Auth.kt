package app.rohini.v2.data.auth

import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.ApiJson
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.TokenSource
import app.rohini.v2.data.api.await
import app.rohini.v2.data.local.LocalState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.Base64

@Serializable
data class Session(
    val accessToken: String,
    val refreshToken: String? = null,
    /** Epoch seconds when the access token expires; Long.MAX_VALUE for a pasted dev token. */
    val expiresAtS: Long = Long.MAX_VALUE,
    val userId: String = "",
)

sealed interface AuthState {
    data object SignedOut : AuthState
    data class SignedIn(val userId: String) : AuthState
}

/** Talks to Supabase's REST auth endpoint. */
interface AuthBackend {
    /** Google ID token -> Supabase session (grant_type=id_token). */
    suspend fun exchangeGoogleIdToken(idToken: String): Session
    suspend fun refresh(refreshToken: String): Session

    /** Best-effort server-side sign-out (revokes the refresh token). Never throws. */
    suspend fun logout(accessToken: String) {}
}

@Serializable
private data class IdTokenRequest(val provider: String, @SerialName("id_token") val idToken: String)

@Serializable
private data class RefreshRequest(@SerialName("refresh_token") val refreshToken: String)

@Serializable
private data class SupabaseUser(val id: String = "")

@Serializable
private data class TokenResponse(
    @SerialName("access_token") val accessToken: String = "",
    @SerialName("refresh_token") val refreshToken: String? = null,
    @SerialName("expires_in") val expiresIn: Long = 3600,
    @SerialName("expires_at") val expiresAt: Long? = null,
    val user: SupabaseUser? = null,
)

class SupabaseAuth(
    supabaseUrl: String,
    private val anonKey: String,
    private val client: OkHttpClient,
    private val nowS: () -> Long = { System.currentTimeMillis() / 1000 },
) : AuthBackend {
    private val base = supabaseUrl.trimEnd('/')
    private val json = "application/json; charset=utf-8".toMediaType()

    override suspend fun exchangeGoogleIdToken(idToken: String): Session =
        token("id_token", ApiJson.encodeToString(IdTokenRequest.serializer(), IdTokenRequest("google", idToken)))

    override suspend fun refresh(refreshToken: String): Session =
        token("refresh_token", ApiJson.encodeToString(RefreshRequest.serializer(), RefreshRequest(refreshToken)))

    override suspend fun logout(accessToken: String) {
        if (base.isBlank()) return
        try {
            val req = Request.Builder().url("$base/auth/v1/logout").header("apikey", anonKey)
                .header("Authorization", "Bearer $accessToken").post("{}".toRequestBody(json)).build()
            client.await(req).close()
        } catch (e: Exception) { /* best effort */ }
    }

    private suspend fun token(grant: String, body: String): Session {
        if (base.isBlank()) throw ApiException(AppError(ErrorCode.UNKNOWN))
        val req = Request.Builder()
            .url("$base/auth/v1/token?grant_type=$grant")
            .header("apikey", anonKey)
            .post(body.toRequestBody(json))
            .build()
        client.await(req).use { resp ->
            val text = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { resp.body?.string().orEmpty() } // never read a socket on Main
            if (!resp.isSuccessful) {
                val code = if (resp.code in 400..403) ErrorCode.UNAUTHORIZED else ErrorCode.UNKNOWN
                throw ApiException(AppError(code, resp.code))
            }
            val t = try { ApiJson.decodeFromString(TokenResponse.serializer(), text) } catch (e: Exception) {
                throw ApiException(AppError(ErrorCode.UNKNOWN), e)
            }
            if (t.accessToken.isBlank()) throw ApiException(AppError(ErrorCode.UNKNOWN))
            return Session(
                accessToken = t.accessToken,
                refreshToken = t.refreshToken,
                expiresAtS = t.expiresAt ?: (nowS() + t.expiresIn),
                userId = t.user?.id ?: jwtSubject(t.accessToken).orEmpty(),
            )
        }
    }
}

/** Best-effort read of the `sub` claim (no signature check; used only to key local per-account flags). */
fun jwtSubject(jwt: String): String? = try {
    val payload = jwt.split(".").getOrNull(1) ?: return null
    val bytes = Base64.getUrlDecoder().decode(payload)
    val obj = ApiJson.parseToJsonElement(String(bytes, Charsets.UTF_8))
    (obj as? kotlinx.serialization.json.JsonObject)?.get("sub")?.let { (it as? kotlinx.serialization.json.JsonPrimitive)?.content }
} catch (e: Exception) {
    null
}

/** Owns the signed-in session: persists it encrypted, refreshes it, and clears everything on sign-out. */
class SessionManager(
    private val local: LocalState,
    private val backend: AuthBackend,
    private val nowS: () -> Long = { System.currentTimeMillis() / 1000 },
    private val onSignedOut: () -> Unit = {},
) : TokenSource {
    private val mutex = Mutex()
    private var session: Session? = load()
    private val _state = MutableStateFlow(stateOf(session))
    val state: StateFlow<AuthState> = _state.asStateFlow()

    private fun load(): Session? = local.loadSession()?.let {
        try { ApiJson.decodeFromString(Session.serializer(), it) } catch (e: Exception) { null }
    }

    private fun stateOf(s: Session?): AuthState = if (s == null) AuthState.SignedOut else AuthState.SignedIn(s.userId)

    private fun set(s: Session?) {
        session = s
        if (s == null) local.clearAll() else local.saveSession(ApiJson.encodeToString(Session.serializer(), s))
        _state.value = stateOf(s)
    }

    val userId: String? get() = session?.userId

    override suspend fun accessToken(): String? = mutex.withLock {
        val s = session ?: return@withLock null
        if (s.expiresAtS - nowS() > 60) return@withLock s.accessToken
        refreshLocked(s)?.accessToken
    }

    override suspend fun refresh(): String? = mutex.withLock { session?.let { refreshLocked(it)?.accessToken } }

    private suspend fun refreshLocked(s: Session): Session? {
        val rt = s.refreshToken ?: return null
        return try {
            backend.refresh(rt).also { set(it) }
        } catch (e: ApiException) {
            // A refresh refused by the server ends the session; a network failure keeps it (the old token may still work).
            if (e.error.code == ErrorCode.UNAUTHORIZED) null else s
        }
    }

    /** A different account must never see the previous account's cached data. */
    private fun signedIn(s: Session) {
        val previous = load()?.userId
        if (!previous.isNullOrEmpty() && previous != s.userId) local.clearAll()
        set(s)
    }

    override fun onSessionExpired() {
        // Tokens are no longer valid. Keep cached case data until the person signs in again or signs out.
        _state.value = AuthState.SignedOut
        session = null
    }

    suspend fun signInWithGoogleIdToken(idToken: String) {
        val s = backend.exchangeGoogleIdToken(idToken)
        mutex.withLock { signedIn(s) }
    }

    /** Debug builds only: use a pasted token from the local test backend. */
    suspend fun signInWithDevToken(token: String) {
        val t = token.trim()
        if (t.isEmpty()) throw ApiException(AppError(ErrorCode.VALIDATION))
        mutex.withLock { signedIn(Session(t, null, Long.MAX_VALUE, jwtSubject(t) ?: "dev")) }
    }

    /**
     * Local data is always cleared. First, best effort and time-boxed: [beforeClear] (e.g. revoke share links) and the
     * Supabase logout. A network failure never blocks signing out.
     */
    suspend fun signOut(beforeClear: suspend () -> Unit = {}) {
        val token = session?.accessToken
        try {
            kotlinx.coroutines.withTimeoutOrNull(6000) {
                try { beforeClear() } catch (e: Exception) { /* best effort */ }
                if (token != null) backend.logout(token)
            }
        } catch (e: Exception) { /* best effort */ }
        mutex.withLock { set(null) }
        onSignedOut()
    }
}
