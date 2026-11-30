package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.domain.SectionView
import app.rohini.v2.domain.buildSectionViews
import app.rohini.v2.domain.questionsToCopy
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ResultUiState(
    val loading: Boolean = true,
    val result: Result? = null,
    val sections: List<SectionView> = emptyList(),
    val fromCache: Boolean = false,
    val savedAt: String? = null,
    /** 409 case_not_ready: send the person back to progress. */
    val notReady: Boolean = false,
    val error: AppError? = null,
    val retrying: Boolean = false,
    val retried: Boolean = false,
    val online: Boolean = true,
    val notFound: Boolean = false,
    val deleting: Boolean = false,
    val deleted: Boolean = false,
) {
    val incomplete: Boolean get() = result?.completeness == "incomplete"
    val allEmpty: Boolean get() = result != null && sections.isEmpty() && result.topQuestions.isEmpty()
    val questionsText: String get() = result?.let(::questionsToCopy).orEmpty()
}

class ResultViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    connectivity: Connectivity,
) : ViewModel() {
    private val _state = MutableStateFlow(ResultUiState())
    val state: StateFlow<ResultUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch { connectivity.online.collect { o -> _state.update { it.copy(online = o) } } }
        load()
    }

    fun load() {
        _state.update { it.copy(loading = true, error = null, notReady = false) }
        viewModelScope.launch {
            try {
                val r = repo.result(caseId)
                _state.update {
                    it.copy(loading = false, result = r.value, sections = buildSectionViews(r.value), fromCache = r.fromCache, savedAt = r.savedAt)
                }
            } catch (e: ApiException) {
                _state.update {
                    when (e.error.code) {
                        ErrorCode.CASE_NOT_READY -> it.copy(loading = false, notReady = true)
                        ErrorCode.FORBIDDEN_NOT_FOUND -> it.copy(loading = false, notFound = true, error = e.error)
                        else -> it.copy(loading = false, error = e.error)
                    }
                }
            }
        }
    }

    fun delete() {
        if (_state.value.deleting) return
        _state.update { it.copy(deleting = true, error = null) }
        viewModelScope.launch {
            try {
                repo.deleteCase(caseId)
                _state.update { it.copy(deleting = false, deleted = true) }
            } catch (e: ApiException) {
                _state.update { it.copy(deleting = false, error = e.error) }
            }
        }
    }

    /** Retry after incomplete/failed. Server keeps confirmed facts and answers. */
    fun retry() {
        val s = _state.value
        if (s.retrying || !s.online) return
        _state.update { it.copy(retrying = true, error = null) }
        viewModelScope.launch {
            try {
                repo.retry(caseId)
                _state.update { it.copy(retrying = false, retried = true) }
            } catch (e: ApiException) {
                _state.update { it.copy(retrying = false, error = e.error) }
            }
        }
    }
}
