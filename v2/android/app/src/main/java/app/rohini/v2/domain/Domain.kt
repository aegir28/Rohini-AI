package app.rohini.v2.domain

import app.rohini.v2.data.api.CaseStates
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.ResultItem
import app.rohini.v2.data.api.SourceRef
import app.rohini.v2.data.api.Urgent
import app.rohini.v2.data.local.LocalState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** App languages. `tag` is the BCP-47 tag handed to AppCompatDelegate.setApplicationLocales. */
enum class AppLanguage(val wire: String, val tag: String) {
    EN("en", "en"),
    HI("hi", "hi"),
    HINGLISH("hinglish", "hi-Latn");

    companion object {
        fun fromWire(s: String?): AppLanguage = entries.firstOrNull { it.wire == s } ?: EN

        /** Default from the phone language: Hindi phones get Hindi, everything else English. */
        fun defaultFor(phoneLanguage: String?): AppLanguage = if (phoneLanguage == "hi") HI else EN
    }
}

/** Fixed approved texts bundled from shared/fixed_texts.json (used offline; server text wins when present). */
class FixedTexts(private val data: Map<String, Map<String, String>>) {
    fun get(key: String, language: String): String? =
        data[key]?.get(language) ?: data[key]?.get("en")

    val keys: Set<String> get() = data.keys

    companion object {
        fun parse(json: String): FixedTexts {
            val root: JsonObject = Json.parseToJsonElement(json).jsonObject
            val map = root.filterKeys { !it.startsWith("_") }
                .mapValues { (_, v) -> v.jsonObject.mapValues { (_, t) -> t.jsonPrimitive.content } }
            return FixedTexts(map)
        }
    }
}

enum class CaseScreen { UPLOAD, PROGRESS, FACTS, QUESTIONS, RESULT }

/** Which screen a case opens at, decided only by server `state` (journey.md section 5). */
fun screenFor(state: String): CaseScreen = when (state) {
    CaseStates.CREATED -> CaseScreen.UPLOAD
    CaseStates.READING -> CaseScreen.PROGRESS
    CaseStates.FACTS_READY -> CaseScreen.FACTS
    CaseStates.AWAITING_ANSWERS -> CaseScreen.QUESTIONS
    CaseStates.ANALYZING -> CaseScreen.PROGRESS
    CaseStates.COMPLETE, CaseStates.INCOMPLETE -> CaseScreen.RESULT
    CaseStates.FAILED -> CaseScreen.PROGRESS // shows the failed state with retry
    else -> CaseScreen.PROGRESS
}

// ---- urgent-care state ----

data class UrgentEntry(
    val caseId: String,
    val message: String,
    val ruleId: String?,
    val acknowledged: Boolean,
    /** Identifies the alarm (its rule id). A different key means a NEW alarm that must be shown full screen again. */
    val alarmKey: String = ruleId ?: "unknown",
)

/**
 * Remembers which cases have an active urgent flag (from Case, Status, Result or Chat). Once active it stays active
 * for that case. Acknowledgement ("continue") is stored per ALARM (rule id), not per case: a new rule id, or an alarm
 * the caller marks `fresh` (a new chat alarm reply), shows the full-screen message again.
 */
class UrgentTracker(private val local: LocalState, private val fixed: FixedTexts) {
    private val _entries = MutableStateFlow<Map<String, UrgentEntry>>(emptyMap())
    val entries: StateFlow<Map<String, UrgentEntry>> = _entries.asStateFlow()

    fun report(caseId: String, urgent: Urgent?, language: String, fresh: Boolean = false) {
        if (urgent == null || !urgent.active) return
        val message = urgent.message.ifBlank { fixed.get("urgent", language).orEmpty() }
        val key = urgent.ruleId ?: "unknown"
        _entries.update { cur ->
            val old = cur[caseId]
            val ack = when {
                fresh -> false
                old != null && old.alarmKey == key -> old.acknowledged
                else -> key in local.loadUrgentAcks(caseId)
            }
            cur + (caseId to UrgentEntry(caseId, message, urgent.ruleId, ack, key))
        }
    }

    fun isActive(caseId: String): Boolean = _entries.value[caseId] != null

    fun acknowledge(caseId: String) {
        val e = _entries.value[caseId] ?: return
        local.saveUrgentAcks(caseId, local.loadUrgentAcks(caseId) + e.alarmKey)
        _entries.update { cur -> cur[caseId]?.let { cur + (caseId to it.copy(acknowledged = true)) } ?: cur }
    }

    /** Tapping the pinned banner shows the full screen again (not persisted: "continue" stays recorded). */
    fun reopen(caseId: String) {
        _entries.update { cur -> cur[caseId]?.let { cur + (caseId to it.copy(acknowledged = false)) } ?: cur }
    }

    fun forget(caseId: String) = _entries.update { it - caseId }

    fun clear() { _entries.value = emptyMap() }
}

// ---- result view ----

val SECTION_ORDER = listOf("attention", "connections", "changes", "conflicts_missing", "possibilities", "next_steps")

data class SectionView(val id: String, val serverTitle: String, val summary: String, val items: List<ResultItem>)

/** Contract order, empty sections hidden, `possibilities` only if present. Unknown section ids are kept after the known ones. */
fun buildSectionViews(r: Result): List<SectionView> {
    val byId = r.sections.associateBy { it.id }
    val views = mutableListOf<SectionView>()
    for (id in SECTION_ORDER) {
        val s = byId[id]
        if (s != null) {
            views += SectionView(s.id, s.title, s.summary, s.items)
        } else if (id == "next_steps" && r.nextSteps.isNotEmpty()) {
            views += SectionView(id, "", r.nextSteps.joinToString("\n") { it.text },
                r.nextSteps.map { ResultItem(it.id, it.text) })
        }
    }
    r.sections.filter { it.id !in SECTION_ORDER }.forEach { views += SectionView(it.id, it.title, it.summary, it.items) }
    return views.filter { it.summary.isNotBlank() || it.items.isNotEmpty() }
}

fun sourcesFor(r: Result, item: ResultItem): List<SourceRef> =
    r.sources.filter { it.factId in item.sourceFactIds }

fun questionsToCopy(r: Result): String =
    r.topQuestions.mapIndexed { i, q -> "${i + 1}. ${q.text}" }.joinToString("\n")

// ---- uploads: client-side checks (server checks again) ----

object Limits {
    const val MAX_FILE_BYTES = 10L * 1024 * 1024
    const val MAX_FILES = 15
    const val MAX_PAGES = 30
    const val MAX_QUESTIONS = 5
}

private val ALLOWED_MIME = setOf("application/pdf", "image/png", "image/jpeg", "image/jpg")
private val ALLOWED_EXT = setOf("pdf", "png", "jpg", "jpeg")

sealed interface UploadCheck {
    data object Ok : UploadCheck
    data class Rejected(val code: app.rohini.v2.data.api.ErrorCode) : UploadCheck
}

fun checkUpload(name: String, mime: String?, sizeBytes: Long, existingCount: Int): UploadCheck {
    val ext = name.substringAfterLast('.', "").lowercase()
    val typeOk = (mime?.lowercase() in ALLOWED_MIME) || (mime.isNullOrBlank() && ext in ALLOWED_EXT)
    return when {
        !typeOk -> UploadCheck.Rejected(app.rohini.v2.data.api.ErrorCode.UNSUPPORTED_TYPE)
        existingCount >= Limits.MAX_FILES -> UploadCheck.Rejected(app.rohini.v2.data.api.ErrorCode.TOO_MANY_FILES)
        sizeBytes > Limits.MAX_FILE_BYTES -> UploadCheck.Rejected(app.rohini.v2.data.api.ErrorCode.FILE_TOO_LARGE)
        else -> UploadCheck.Ok
    }
}
