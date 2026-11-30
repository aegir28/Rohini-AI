package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.AnswerItem
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.Question
import app.rohini.v2.data.local.AnswerDraft
import app.rohini.v2.data.local.DraftAnswer
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.domain.Limits
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class QuestionsUiState(
    val loading: Boolean = true,
    val questions: List<Question> = emptyList(),
    val index: Int = 0,
    /** Entry exists once a question was answered or skipped. Current (unsaved) input lives in `current`. */
    val answers: Map<String, DraftAnswer> = emptyMap(),
    val current: DraftAnswer = DraftAnswer(),
    val submitting: Boolean = false,
    val submitted: Boolean = false,
    val error: AppError? = null,
) {
    val question: Question? get() = questions.getOrNull(index)
    val isLast: Boolean get() = index >= questions.lastIndex
    val none: Boolean get() = !loading && questions.isEmpty() && error == null
}

class QuestionsViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    private val local: LocalState,
) : ViewModel() {
    private val _state = MutableStateFlow(QuestionsUiState())
    val state: StateFlow<QuestionsUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            try {
                val qs = repo.questions(caseId).take(Limits.MAX_QUESTIONS)
                val draft = local.loadAnswerDraft(caseId)
                val answers = draft?.answers.orEmpty()
                // restart: reopen at the first unanswered question
                val idx = qs.indexOfFirst { it.id !in answers }.let { if (it < 0) (qs.lastIndex).coerceAtLeast(0) else it }
                val cur = qs.getOrNull(idx)?.let { answers[it.id] } ?: DraftAnswer()
                _state.value = QuestionsUiState(false, qs, idx, answers, cur)
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.error) }
            }
        }
    }

    private fun persist(s: QuestionsUiState) = local.saveAnswerDraft(caseId, AnswerDraft(s.answers, s.index))

    fun toggleChoice(choiceId: String, multi: Boolean) = _state.update { s ->
        val cur = s.current
        val ids = if (multi) (if (choiceId in cur.choiceIds) cur.choiceIds - choiceId else cur.choiceIds + choiceId) else listOf(choiceId)
        s.copy(current = cur.copy(choiceIds = ids, skipped = false))
    }

    fun setText(t: String) = _state.update { it.copy(current = it.current.copy(text = t, skipped = false)) }

    private fun commitCurrent(s: QuestionsUiState, skip: Boolean): QuestionsUiState {
        val q = s.question ?: return s
        val a = if (skip || (s.current.choiceIds.isEmpty() && s.current.text.isBlank())) DraftAnswer(skipped = true) else s.current
        return s.copy(answers = s.answers + (q.id to a))
    }

    fun next() {
        _state.update { s0 ->
            val s = commitCurrent(s0, skip = false)
            if (s.isLast) return@update s
            val idx = s.index + 1
            s.copy(index = idx, current = s.answers[s.questions[idx].id] ?: DraftAnswer()).also(::persist)
        }
    }

    fun skip() {
        _state.update { s0 ->
            val s = commitCurrent(s0, skip = true)
            if (s.isLast) return@update s.copy(current = DraftAnswer(skipped = true)).also(::persist)
            val idx = s.index + 1
            s.copy(index = idx, current = s.answers[s.questions[idx].id] ?: DraftAnswer()).also(::persist)
        }
    }

    /** Back = previous question; what was typed on this one is kept. */
    fun back() {
        _state.update { s0 ->
            if (s0.index == 0) return@update s0
            val s = if (s0.question != null && (s0.current.choiceIds.isNotEmpty() || s0.current.text.isNotBlank())) commitCurrent(s0, false) else s0
            val idx = s.index - 1
            s.copy(index = idx, current = s.answers[s.questions[idx].id] ?: DraftAnswer()).also(::persist)
        }
    }

    fun skipAll() {
        _state.update { s -> s.copy(answers = s.questions.associate { it.id to DraftAnswer(skipped = true) }, current = DraftAnswer(skipped = true)) }
        submit()
    }

    fun submit() {
        val s0 = _state.value
        if (s0.submitting) return
        val q = s0.question
        val emptyInput = s0.current.choiceIds.isEmpty() && s0.current.text.isBlank()
        val s = if (q != null && !(emptyInput && q.id in s0.answers)) commitCurrent(s0, false) else s0
        _state.value = s.copy(submitting = true, error = null).also(::persist)
        val items = s.questions.map { q ->
            val a = s.answers[q.id] ?: DraftAnswer(skipped = true)
            if (a.skipped) AnswerItem(q.id, skipped = true)
            else AnswerItem(q.id, choiceIds = a.choiceIds.takeIf { it.isNotEmpty() }, text = a.text.takeIf { it.isNotBlank() })
        }
        viewModelScope.launch {
            try {
                repo.submitAnswers(caseId, items)
                _state.update { it.copy(submitting = false, submitted = true) }
            } catch (e: ApiException) {
                _state.update { it.copy(submitting = false, error = e.error) } // answers stay in the draft
            }
        }
    }
}
