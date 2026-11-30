package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.auth.SessionManager
import app.rohini.v2.data.local.SettingsStore
import app.rohini.v2.domain.AppLanguage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Gets a Google ID token (Credential Manager on a device). Throws [ApiException] with UNKNOWN on failure/cancel. */
fun interface GoogleIdTokenSource {
    suspend fun getIdToken(): String
}

data class SignInUiState(val loading: Boolean = false, val error: AppError? = null, val done: Boolean = false)

class SignInViewModel(
    private val session: SessionManager,
    private val google: GoogleIdTokenSource,
) : ViewModel() {
    private val _state = MutableStateFlow(SignInUiState())
    val state: StateFlow<SignInUiState> = _state.asStateFlow()

    fun signInWithGoogle() {
        if (_state.value.loading) return
        _state.value = SignInUiState(loading = true)
        viewModelScope.launch {
            try {
                session.signInWithGoogleIdToken(google.getIdToken())
                _state.value = SignInUiState(done = true)
            } catch (e: ApiException) {
                _state.value = SignInUiState(error = e.error)
            } catch (e: Exception) {
                _state.value = SignInUiState(error = AppError(ErrorCode.UNKNOWN))
            }
        }
    }

    /** Debug builds only (the UI that calls this is not in release). */
    fun signInWithDevToken(token: String) {
        _state.value = SignInUiState(loading = true)
        viewModelScope.launch {
            try {
                session.signInWithDevToken(token)
                _state.value = SignInUiState(done = true)
            } catch (e: ApiException) {
                _state.value = SignInUiState(error = e.error)
            }
        }
    }
}

data class SettingsUiState(val language: AppLanguage, val flagSecure: Boolean, val confirmSignOut: Boolean = false, val signedOut: Boolean = false)

class SettingsViewModel(
    private val settings: SettingsStore,
    private val session: SessionManager,
    private val phoneLanguage: () -> String?,
    private val beforeSignOut: suspend () -> Unit = {},
    private val applyLocale: (AppLanguage) -> Unit,
) : ViewModel() {
    private val _state = MutableStateFlow(
        SettingsUiState(settings.language ?: AppLanguage.defaultFor(phoneLanguage()), settings.flagSecure),
    )
    val state: StateFlow<SettingsUiState> = _state.asStateFlow()

    fun setLanguage(l: AppLanguage) {
        settings.language = l
        _state.update { it.copy(language = l) }
        applyLocale(l)
    }

    fun setFlagSecure(on: Boolean) {
        settings.flagSecure = on
        _state.update { it.copy(flagSecure = on) }
    }

    fun askSignOut() = _state.update { it.copy(confirmSignOut = true) }
    fun cancelSignOut() = _state.update { it.copy(confirmSignOut = false) }

    /** Clears the session, encrypted cache, drafts and share info from this phone. */
    fun signOut() {
        viewModelScope.launch {
            session.signOut(beforeSignOut)
            _state.update { it.copy(confirmSignOut = false, signedOut = true) }
        }
    }
}

data class ConsentUiState(val checked: Boolean = false, val accepted: Boolean = false)

class ConsentViewModel(private val settings: SettingsStore, private val userId: () -> String?) : ViewModel() {
    private val _state = MutableStateFlow(ConsentUiState())
    val state: StateFlow<ConsentUiState> = _state.asStateFlow()

    fun setChecked(c: Boolean) = _state.update { it.copy(checked = c) }

    fun accept() {
        if (!_state.value.checked) return
        settings.acceptConsent(userId().orEmpty())
        _state.update { it.copy(accepted = true) }
    }
}
