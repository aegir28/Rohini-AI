package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.CaseStates
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Step
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.domain.screenFor
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

const val SLOW_AFTER_S = 120

/** Poll spacing: normal pace; after errors back off (x2 up to 60 s); after rate_limited wait at least `retry_after_s`. */
fun nextPollDelayMs(baseMs: Long, consecutiveFailures: Int, error: AppError?): Long = when {
    error?.code == ErrorCode.RATE_LIMITED -> maxOf(baseMs, (error.retryAfterS ?: 30) * 1000L)
    consecutiveFailures > 0 -> minOf(baseMs * (1L shl minOf(consecutiveFailures, 5)), maxOf(baseMs, 60_000L))
    else -> baseMs
}

data class ProgressUiState(
    val loaded: Boolean = false,
    val caseState: String = CaseStates.READING,
    val elapsedS: Int = 0,
    /** Steps with `skipped` removed. */
    val steps: List<Step> = emptyList(),
    val reviewRunning: Boolean = false,
    val error: AppError? = null,
    val retrying: Boolean = false,
    val online: Boolean = true,
    val notFound: Boolean = false,
    val unauthorized: Boolean = false,
) {
    val slow: Boolean get() = elapsedS >= SLOW_AFTER_S && caseState in setOf(CaseStates.READING, CaseStates.ANALYZING)
    val failed: Boolean get() = caseState == CaseStates.FAILED
    val doneCount: Int get() = steps.count { it.status == "done" }

    /** Where the person may go next (a button; never automatic). Null while the review is still working. */
    val next: CaseScreen? get() = when (caseState) {
        CaseStates.FACTS_READY, CaseStates.AWAITING_ANSWERS, CaseStates.COMPLETE, CaseStates.INCOMPLETE -> screenFor(caseState)
        else -> null
    }
}

class ProgressViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    connectivity: Connectivity,
    private val pollMs: Long = 3000,
) : ViewModel() {
    private val _state = MutableStateFlow(ProgressUiState())
    val state: StateFlow<ProgressUiState> = _state.asStateFlow()
    private var job: Job? = null

    init {
        viewModelScope.launch { connectivity.online.collect { o -> _state.update { it.copy(online = o) } } }
        startPolling()
    }

    private fun terminal(state: String) = state in setOf(CaseStates.AWAITING_ANSWERS, CaseStates.COMPLETE, CaseStates.INCOMPLETE, CaseStates.FAILED)

    private fun startPolling() {
        job?.cancel()
        job = viewModelScope.launch {
            var failures = 0
            var lastError: AppError? = null
            while (true) {
                try {
                    val s = repo.status(caseId)
                    _state.update {
                        it.copy(
                            loaded = true, caseState = s.state, elapsedS = s.elapsedS, reviewRunning = s.reviewRunning,
                            steps = s.steps.filter { st -> st.status != "skipped" }, error = null,
                        )
                    }
                    failures = 0; lastError = null
                    if (terminal(s.state)) return@launch
                } catch (e: ApiException) {
                    failures++; lastError = e.error
                    when (e.error.code) {
                        ErrorCode.UNAUTHORIZED -> { _state.update { it.copy(error = e.error, unauthorized = true) }; return@launch }
                        ErrorCode.FORBIDDEN_NOT_FOUND -> { _state.update { it.copy(error = e.error, notFound = true) }; return@launch }
                        ErrorCode.BUDGET_EXHAUSTED -> { _state.update { it.copy(error = e.error) }; return@launch } // retrying cannot help
                        else -> _state.update { it.copy(error = e.error) } // keep polling (slower); steps stay on screen
                    }
                }
                delay(nextPollDelayMs(pollMs, failures, lastError))
            }
        }
    }

    fun refreshNow() = startPolling()

    fun stopPolling() { job?.cancel() }

    override fun onCleared() { job?.cancel() }

    /** Retry after `failed`: keeps confirmed facts and answers (server side), goes back to polling. */
    fun retry() {
        if (_state.value.retrying || !_state.value.online) return
        _state.update { it.copy(retrying = true, error = null) }
        viewModelScope.launch {
            try {
                repo.retry(caseId)
                _state.update { it.copy(retrying = false, caseState = CaseStates.ANALYZING) }
                startPolling()
            } catch (e: ApiException) {
                _state.update { it.copy(retrying = false, error = e.error) }
            }
        }
    }
}
