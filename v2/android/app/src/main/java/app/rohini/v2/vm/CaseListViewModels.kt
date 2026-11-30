package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.Case
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.local.LastLocation
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.domain.screenFor
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CaseListUiState(
    val loading: Boolean = true,
    val cases: List<Case> = emptyList(),
    val fromCache: Boolean = false,
    val error: AppError? = null,
    val online: Boolean = true,
    val creating: Boolean = false,
    /** Set once a new case exists: open it at Upload. Consumed by the screen. */
    val openNew: String? = null,
    val deleteFailed: Boolean = false,
    val unauthorized: Boolean = false,
    val justCameOnline: Boolean = false,
)

class CaseListViewModel(
    private val repo: CaseRepository,
    private val connectivity: Connectivity,
    private val language: () -> AppLanguage,
) : ViewModel() {
    private val _state = MutableStateFlow(CaseListUiState())
    val state: StateFlow<CaseListUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            var was = connectivity.online.value
            connectivity.online.collect { o ->
                _state.update { it.copy(online = o, justCameOnline = o && !was) }
                if (o && !was) refresh()
                was = o
            }
        }
        refresh()
    }

    fun refresh() {
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            try {
                val r = repo.cases()
                _state.update { it.copy(loading = false, cases = r.value, fromCache = r.fromCache) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.error, unauthorized = e.error.code == ErrorCode.UNAUTHORIZED) }
            }
        }
    }

    fun newCase() {
        if (_state.value.creating || !_state.value.online) return
        _state.update { it.copy(creating = true, error = null) }
        viewModelScope.launch {
            try {
                val c = repo.createCase(language().wire)
                _state.update { it.copy(creating = false, openNew = c.id, cases = listOf(c) + it.cases) }
            } catch (e: ApiException) {
                _state.update { it.copy(creating = false, error = e.error) }
            }
        }
    }

    fun newCaseOpened() = _state.update { it.copy(openNew = null) }

    fun delete(id: String) {
        viewModelScope.launch {
            try {
                repo.deleteCase(id)
                _state.update { s -> s.copy(cases = s.cases.filter { it.id != id }, deleteFailed = false) }
            } catch (e: ApiException) {
                _state.update { it.copy(deleteFailed = true, error = e.error) }
            }
        }
    }

    fun dismissDeleteFailed() = _state.update { it.copy(deleteFailed = false, error = null) }
}

data class CaseEntryUiState(
    val screen: CaseScreen? = null,
    val error: AppError? = null,
    val notFound: Boolean = false,
    val language: String = "en",
)

/** Opens a case at the screen its server `state` calls for (also used to restore after a process restart). */
class CaseEntryViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    private val local: LocalState,
) : ViewModel() {
    private val _state = MutableStateFlow(CaseEntryUiState())
    val state: StateFlow<CaseEntryUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        _state.value = CaseEntryUiState()
        viewModelScope.launch {
            try {
                val c = repo.case(caseId)
                val screen = screenFor(c.value.state)
                local.saveLocation(LastLocation(caseId, screen.name))
                _state.value = CaseEntryUiState(screen = screen, language = c.value.language)
            } catch (e: ApiException) {
                _state.value = CaseEntryUiState(error = e.error, notFound = e.error.code == ErrorCode.FORBIDDEN_NOT_FOUND)
            }
        }
    }
}
