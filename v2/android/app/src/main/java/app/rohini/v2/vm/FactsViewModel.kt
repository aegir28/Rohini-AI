package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.FactPatch
import app.rohini.v2.data.local.FactDecision
import app.rohini.v2.data.repo.CaseRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class FactRow(
    val fact: Fact,
    /** "confirm" | "correct" | "reject" once the person decided (even if the server has not accepted it yet). */
    val decision: String?,
    val pendingSync: Boolean,
    val saving: Boolean = false,
    val error: AppError? = null,
) {
    val decided: Boolean get() = decision != null
    val needsCheck: Boolean get() = !decided && fact.status == "uncertain"
}

data class FactsUiState(
    val loading: Boolean = true,
    val rows: List<FactRow> = emptyList(),
    val fromCache: Boolean = false,
    val loadError: AppError? = null,
) {
    /** Uncertain first, then the rest, each group in server order. */
    val uncertain: List<FactRow> get() = rows.filter { it.needsCheck }
    val others: List<FactRow> get() = rows.filter { !it.needsCheck }
    val remaining: Int get() = uncertain.size
}

class FactsViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    val readOnly: Boolean = false,
) : ViewModel() {
    private val _state = MutableStateFlow(FactsUiState())
    val state: StateFlow<FactsUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        _state.update { it.copy(loading = true, loadError = null) }
        viewModelScope.launch {
            try {
                if (!readOnly) repo.flushPendingDecisions(caseId)
                val loaded = repo.facts(caseId)
                val dec = repo.decisions(caseId)
                _state.value = FactsUiState(false, loaded.value.map { row(it, dec[it.id]) }, loaded.fromCache, null)
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, loadError = e.error) }
            }
        }
    }

    private fun row(f: Fact, d: FactDecision?): FactRow {
        val shown = if (d != null && d.patch.action == "correct") f.copy(
            name = d.patch.name ?: f.name, value = d.patch.value ?: f.value,
            unit = d.patch.unit ?: f.unit, date = d.patch.date ?: f.date, status = "user_reported",
        ) else f
        return FactRow(shown, d?.patch?.action, pendingSync = d != null && !d.synced)
    }

    fun confirm(factId: String) = decide(factId, FactPatch("confirm"))
    fun reject(factId: String) = decide(factId, FactPatch("reject"))
    fun correct(factId: String, name: String?, value: String?, unit: String?, date: String?) =
        decide(factId, FactPatch("correct", name, value, unit, date))

    private fun decide(factId: String, patch: FactPatch) {
        if (readOnly) return
        updateRow(factId) { it.copy(saving = true, error = null) }
        viewModelScope.launch {
            try {
                repo.decideFact(caseId, factId, patch)
                updateRow(factId) { r -> row(r.fact, repo.decisions(caseId)[factId]) }
            } catch (e: ApiException) {
                // the decision is kept locally as pending; the row shows the decided value plus the error
                val d = repo.decisions(caseId)[factId]
                updateRow(factId) { r -> row(r.fact, d).copy(error = e.error) }
            }
        }
    }

    private fun updateRow(factId: String, f: (FactRow) -> FactRow) =
        _state.update { s -> s.copy(rows = s.rows.map { if (it.fact.id == factId) f(it) else it }) }
}
