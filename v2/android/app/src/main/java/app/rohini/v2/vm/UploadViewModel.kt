package app.rohini.v2.vm

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.Document
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.UploadFile
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.domain.UploadCheck
import app.rohini.v2.domain.checkUpload
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** A file chosen by the person, not yet uploaded. */
class PickedFile(
    val name: String, val mime: String?, val sizeBytes: Long,
    /** Called once the file is no longer needed (upload succeeded, failed or was rejected): deletes temporary copies. */
    val cleanup: () -> Unit = {},
    val open: () -> java.io.InputStream,
) {
    fun withCleanup(c: () -> Unit) = PickedFile(name, mime, sizeBytes, c, open)
}

/** Source of per-document status for polling. The default asks the server (contract v1.1 `GET /cases/{id}/documents`). */
fun interface DocumentStatusSource {
    suspend fun statusOf(caseId: String, docId: String): Document?
}

enum class UploadPhase { UPLOADING, CHECKING, OK, REJECTED }

data class UploadItem(
    val key: String,
    val name: String,
    val phase: UploadPhase,
    val doc: Document? = null,
    /** Set when phase == REJECTED because of a typed error. */
    val error: ErrorCode? = null,
    /** Set when the server could not read it (status failed). */
    val readFailed: Boolean = false,
) {
    val poorQuality: Boolean get() = doc?.scanQuality == "poor"
}

data class UploadUiState(
    val items: List<UploadItem> = emptyList(),
    val goal: String = "",
    val starting: Boolean = false,
    val started: Boolean = false,
    val error: AppError? = null,
    val online: Boolean = true,
) {
    val usable: Int get() = items.count { it.phase == UploadPhase.OK || it.phase == UploadPhase.CHECKING }
    val busy: Boolean get() = items.any { it.phase == UploadPhase.UPLOADING }
    val canStart: Boolean get() = usable > 0 && !busy && !starting && online
}

class UploadViewModel(
    private val caseId: String,
    private val repo: CaseRepository,
    private val local: LocalState,
    connectivity: Connectivity,
    statusSource: DocumentStatusSource? = null,
    private val pollMs: Long = 2000,
    private val maxPolls: Int = 30,
) : ViewModel() {
    private val _state = MutableStateFlow(UploadUiState())
    val state: StateFlow<UploadUiState> = _state.asStateFlow()
    private var counter = 0
    private val statusSource: DocumentStatusSource = statusSource
        ?: DocumentStatusSource { c, id -> repo.refreshDocuments(c).firstOrNull { it.id == id } }

    init {
        val existing = repo.documents(caseId).map { UploadItem("d-${it.id}", it.name, phaseFor(it), it, readFailed = it.status == "failed") }
        _state.value = UploadUiState(items = existing, goal = local.loadGoalDraft(caseId), online = connectivity.online.value)
        viewModelScope.launch { connectivity.online.collect { o -> _state.update { it.copy(online = o) } } }
        restoreFromServer()
    }

    /** Restart / reopen: the server's file list is the truth; files still being uploaded or rejected on this screen stay. */
    private fun restoreFromServer() {
        viewModelScope.launch {
            val docs = try { repo.refreshDocuments(caseId) } catch (e: ApiException) { return@launch }
            _state.update { s ->
                val local = s.items.filter { it.doc == null }
                val server = docs.map { d ->
                    s.items.firstOrNull { it.doc?.id == d.id }?.copy(doc = d, phase = phaseFor(d), readFailed = d.status == "failed")
                        ?: UploadItem("d-${d.id}", d.name, phaseFor(d), d, readFailed = d.status == "failed")
                }
                s.copy(items = server + local)
            }
            _state.value.items.filter { it.phase == UploadPhase.CHECKING }.forEach { poll(it.key) }
        }
    }

    private fun phaseFor(d: Document) = when (d.status) {
        "read" -> UploadPhase.OK
        "failed" -> UploadPhase.REJECTED
        "queued", "reading" -> UploadPhase.CHECKING
        else -> UploadPhase.OK
    }

    fun setGoal(text: String) {
        _state.update { it.copy(goal = text) }
        local.saveGoalDraft(caseId, text)
    }

    fun dismissError() = _state.update { it.copy(error = null) }

    fun add(files: List<PickedFile>) {
        for (f in files) {
            val key = "u-${counter++}"
            val counted = _state.value.items.count { it.phase != UploadPhase.REJECTED }
            when (val c = checkUpload(f.name, f.mime, f.sizeBytes, counted)) {
                is UploadCheck.Rejected -> {
                    f.cleanup()
                    _state.update { it.copy(items = it.items + UploadItem(key, f.name, UploadPhase.REJECTED, error = c.code)) }
                }
                UploadCheck.Ok -> {
                    _state.update { it.copy(items = it.items + UploadItem(key, f.name, UploadPhase.UPLOADING)) }
                    viewModelScope.launch { upload(key, f) }
                }
            }
        }
    }

    private suspend fun upload(key: String, f: PickedFile) {
        try {
            uploadInner(key, f)
        } finally {
            f.cleanup()
        }
    }

    private suspend fun uploadInner(key: String, f: PickedFile) {
        try {
            val doc = repo.upload(caseId, UploadFile(f.name, f.mime ?: "application/octet-stream", f.sizeBytes, f.open))
            replace(key) { it.copy(doc = doc, phase = phaseFor(doc), readFailed = doc.status == "failed") }
            if (phaseFor(doc) == UploadPhase.CHECKING) poll(key)
        } catch (e: ApiException) {
            replace(key) { it.copy(phase = UploadPhase.REJECTED, error = e.error.code) }
            // one rejected file never blocks the others; auth/connectivity problems are also shown on the screen
            if (e.error.code == ErrorCode.UNAUTHORIZED || e.error.isConnectivity) _state.update { it.copy(error = e.error) }
        }
    }

    private fun poll(key: String) {
        viewModelScope.launch {
            repeat(maxPolls) {
                val item = _state.value.items.firstOrNull { it.key == key } ?: return@launch
                val doc = item.doc ?: return@launch
                if (item.phase != UploadPhase.CHECKING) return@launch
                var rateLimited: AppError? = null
                val fresh = try { statusSource.statusOf(caseId, doc.id) } catch (e: ApiException) {
                    if (e.error.code == ErrorCode.RATE_LIMITED) rateLimited = e.error
                    null
                }
                if (rateLimited != null) { // respect retry_after_s, keep waiting
                    delay(nextPollDelayMs(pollMs, 1, rateLimited))
                    return@repeat
                }
                if (fresh == null) {
                    // no newer information available: treat as accepted; reading continues on the server
                    replace(key) { it.copy(phase = UploadPhase.OK) }
                    return@launch
                }
                replace(key) { it.copy(doc = fresh, phase = phaseFor(fresh), readFailed = fresh.status == "failed") }
                if (phaseFor(fresh) != UploadPhase.CHECKING) return@launch
                delay(pollMs)
            }
            replace(key) { if (it.phase == UploadPhase.CHECKING) it.copy(phase = UploadPhase.OK) else it }
        }
    }

    private fun replace(key: String, f: (UploadItem) -> UploadItem) =
        _state.update { s -> s.copy(items = s.items.map { if (it.key == key) f(it) else it }) }

    fun remove(key: String) {
        val item = _state.value.items.firstOrNull { it.key == key } ?: return
        val doc = item.doc
        if (doc == null) {
            _state.update { s -> s.copy(items = s.items.filter { it.key != key }) }
            return
        }
        viewModelScope.launch {
            try {
                repo.removeDocument(caseId, doc.id)
                _state.update { s -> s.copy(items = s.items.filter { it.key != key }) }
            } catch (e: ApiException) {
                _state.update { it.copy(error = e.error) }
            }
        }
    }

    fun start() {
        val s = _state.value
        if (!s.canStart) return
        _state.update { it.copy(starting = true, error = null) }
        viewModelScope.launch {
            try {
                repo.analyze(caseId, s.goal.takeIf { it.isNotBlank() })
                _state.update { it.copy(starting = false, started = true) }
            } catch (e: ApiException) {
                _state.update { it.copy(starting = false, error = e.error) }
            }
        }
    }
}
