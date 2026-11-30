package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ShareInfo
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ChatMessage(val fromUser: Boolean, val text: String, val refused: Boolean = false, val sourceFactIds: List<String> = emptyList())

data class ChatUiState(
    val messages: List<ChatMessage> = emptyList(),
    val draft: String = "",
    val sending: Boolean = false,
    val error: AppError? = null,
    val online: Boolean = true,
) {
    val canSend: Boolean get() = draft.isNotBlank() && !sending && online
}

class ChatViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    private val local: LocalState,
    connectivity: Connectivity,
) : ViewModel() {
    private val _state = MutableStateFlow(ChatUiState(draft = local.loadChatDraft(caseId)))
    val state: StateFlow<ChatUiState> = _state.asStateFlow()

    init { viewModelScope.launch { connectivity.online.collect { o -> _state.update { it.copy(online = o) } } } }

    fun setDraft(t: String) {
        _state.update { it.copy(draft = t) }
        local.saveChatDraft(caseId, t)
    }

    fun send() {
        val s = _state.value
        if (!s.canSend) return
        val msg = s.draft.trim()
        _state.update { it.copy(sending = true, error = null, messages = it.messages + ChatMessage(true, msg)) }
        viewModelScope.launch {
            try {
                val r = repo.chat(caseId, msg) // urgent in the reply is reported by the repository
                local.saveChatDraft(caseId, "")
                _state.update {
                    it.copy(sending = false, draft = "", messages = it.messages + ChatMessage(false, r.answer, r.refused, r.sourceFactIds))
                }
            } catch (e: ApiException) {
                // keep the typed text so nothing is lost; drop the unsent bubble
                _state.update { it.copy(sending = false, error = e.error, messages = it.messages.dropLast(1)) }
            }
        }
    }
}

data class ShareUiState(
    val share: ShareInfo? = null,
    val busy: Boolean = false,
    val error: AppError? = null,
    val online: Boolean = true,
)

class ShareViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    connectivity: Connectivity,
) : ViewModel() {
    private val _state = MutableStateFlow(ShareUiState(share = repo.activeShare(caseId)))
    val state: StateFlow<ShareUiState> = _state.asStateFlow()

    init { viewModelScope.launch { connectivity.online.collect { o -> _state.update { it.copy(online = o) } } } }

    fun create() {
        if (_state.value.busy || !_state.value.online) return
        _state.update { it.copy(busy = true, error = null) }
        viewModelScope.launch {
            try {
                val s = repo.createShare(caseId)
                _state.update { it.copy(busy = false, share = s) }
            } catch (e: ApiException) {
                _state.update { it.copy(busy = false, error = e.error) }
            }
        }
    }

    fun revoke() {
        val token = _state.value.share?.token ?: return
        _state.update { it.copy(busy = true, error = null) }
        viewModelScope.launch {
            try {
                repo.revokeShare(caseId, token)
                _state.update { it.copy(busy = false, share = null) }
            } catch (e: ApiException) {
                _state.update { it.copy(busy = false, error = e.error) }
            }
        }
    }
}
