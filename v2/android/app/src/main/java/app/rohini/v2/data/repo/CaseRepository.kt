package app.rohini.v2.data.repo

import app.rohini.v2.data.api.AnswerItem
import app.rohini.v2.data.api.ApiException
import app.rohini.v2.data.api.Case
import app.rohini.v2.data.api.ChatReply
import app.rohini.v2.data.api.Document
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.FactPatch
import app.rohini.v2.data.api.Question
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.RohiniApi
import app.rohini.v2.data.api.ShareInfo
import app.rohini.v2.data.api.Status
import app.rohini.v2.data.api.UploadFile
import app.rohini.v2.data.local.CachedResult
import app.rohini.v2.data.local.FactDecision
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.domain.UrgentTracker
import kotlinx.coroutines.flow.StateFlow

/** A value plus whether it came from the encrypted phone copy (offline) and when that copy was saved. */
data class Loaded<T>(val value: T, val fromCache: Boolean = false, val savedAt: String? = null)

/** Whether the phone has a network (used to disable chat/upload/share/retry with a reason). */
interface Connectivity {
    val online: StateFlow<Boolean>
}

/**
 * The only place that talks to the API for case data. Keeps the encrypted phone copy up to date, falls back to it when
 * the network is down, and reports every urgent flag it sees to the [UrgentTracker].
 */
class CaseRepository(
    private val api: RohiniApi,
    private val local: LocalState,
    private val urgent: UrgentTracker,
    private val nowIso: () -> String = { java.time.Instant.now().toString() },
    /** Extra local clean-up when a case is deleted (e.g. temporary camera captures). */
    private val onWipe: () -> Unit = {},
) {
    private fun languageOf(caseId: String) = local.loadCase(caseId)?.language ?: "en"

    private inline fun <T> orCache(cached: () -> T?, call: () -> T): Loaded<T> {
        return try {
            Loaded(call())
        } catch (e: ApiException) {
            val c = if (e.error.isConnectivity) cached() else null
            if (c != null) Loaded(c, fromCache = true) else throw e
        }
    }

    // ---- cases ----
    suspend fun cases(): Loaded<List<Case>> {
        val r = orCache({ local.loadCases() }) { api.listCases().also { local.saveCases(it); it.forEach { c -> local.saveCase(c) } } }
        r.value.forEach { urgent.report(it.id, it.urgent, it.language) }
        return r
    }

    suspend fun case(id: String): Loaded<Case> {
        val r = try {
            orCache({ local.loadCase(id) }) { api.getCase(id).also { local.saveCase(it) } }
        } catch (e: ApiException) {
            if (e.error.code == ErrorCode.FORBIDDEN_NOT_FOUND) local.clearCase(id)
            throw e
        }
        urgent.report(id, r.value.urgent, r.value.language)
        return r
    }

    suspend fun createCase(language: String): Case {
        val c = api.createCase(language)
        local.saveCase(c)
        local.saveCases(listOf(c) + (local.loadCases() ?: emptyList()))
        return c
    }

    suspend fun deleteCase(id: String) {
        try {
            api.deleteCase(id)
        } catch (e: ApiException) {
            if (e.error.code != ErrorCode.FORBIDDEN_NOT_FOUND) throw e // already gone: still clean up the phone copy
        }
        local.clearCase(id)
        urgent.forget(id)
        onWipe()
    }

    /** Best effort at sign-out: turns off every share link this phone knows about (links are bearer URLs valid 24 h). */
    suspend fun revokeAllShares() {
        val ids = (local.loadCases() ?: emptyList()).map { it.id }
        for (id in ids) {
            val share = local.loadShare(id) ?: continue
            try { api.revokeShare(id, share.token) } catch (e: ApiException) { /* best effort */ }
        }
    }

    // ---- documents ----
    fun documents(caseId: String): List<Document> = local.loadDocuments(caseId)

    suspend fun upload(caseId: String, file: UploadFile): Document {
        val d = api.uploadDocument(caseId, file)
        local.saveDocuments(caseId, local.loadDocuments(caseId).filter { it.id != d.id } + d)
        return d
    }

    /** Server list of files (v1.1). Replaces the local record on success. */
    suspend fun refreshDocuments(caseId: String): List<Document> =
        api.documents(caseId).also { local.saveDocuments(caseId, it) }

    suspend fun removeDocument(caseId: String, docId: String) {
        api.deleteDocument(caseId, docId)
        local.saveDocuments(caseId, local.loadDocuments(caseId).filter { it.id != docId })
    }

    suspend fun analyze(caseId: String, goal: String?) {
        api.analyze(caseId, goal)
        local.saveGoalDraft(caseId, "")
    }

    // ---- status / facts / questions / answers ----
    suspend fun status(caseId: String): Status =
        api.status(caseId).also { urgent.report(caseId, it.urgent, languageOf(caseId)) }

    suspend fun facts(caseId: String): Loaded<List<Fact>> =
        orCache({ local.loadFacts(caseId) }) { api.facts(caseId).also { local.saveFacts(caseId, it) } }

    fun decisions(caseId: String): Map<String, FactDecision> = local.loadDecisions(caseId)

    /** Sends a decision. If the send fails the decision is kept locally as pending so nothing is lost. */
    suspend fun decideFact(caseId: String, factId: String, patch: FactPatch) {
        val cur = local.loadDecisions(caseId)
        try {
            api.patchFact(caseId, factId, patch)
            local.saveDecisions(caseId, cur + (factId to FactDecision(patch, synced = true)))
        } catch (e: ApiException) {
            local.saveDecisions(caseId, cur + (factId to FactDecision(patch, synced = false)))
            throw e
        }
    }

    /** Re-sends every decision that failed before. Returns the number still pending. */
    suspend fun flushPendingDecisions(caseId: String): Int {
        var pending = 0
        for ((factId, d) in local.loadDecisions(caseId).filterValues { !it.synced }) {
            try { decideFact(caseId, factId, d.patch) } catch (e: ApiException) { pending++ }
        }
        return pending
    }

    suspend fun questions(caseId: String): List<Question> = api.questions(caseId)

    suspend fun submitAnswers(caseId: String, answers: List<AnswerItem>) {
        api.submitAnswers(caseId, answers)
        local.clearAnswerDraft(caseId)
    }

    // ---- result ----
    suspend fun result(caseId: String): Loaded<Result> {
        val r = try {
            val fresh = api.result(caseId)
            val saved = nowIso()
            local.saveResult(caseId, CachedResult(fresh, saved))
            Loaded(fresh, false, saved)
        } catch (e: ApiException) {
            val c = if (e.error.isConnectivity) local.loadResult(caseId) else null
            if (c != null) Loaded(c.result, true, c.savedAt) else throw e
        }
        urgent.report(caseId, r.value.urgent, r.value.language)
        return r
    }

    suspend fun retry(caseId: String) = api.retry(caseId)

    suspend fun chat(caseId: String, message: String): ChatReply =
        api.chat(caseId, message).also {
            // an answer that IS the urgent message is a newly raised alarm: show the full screen again even for the same rule
            val raisedNow = it.urgent?.active == true && it.answer.trim() == it.urgent.message.trim() && it.answer.isNotBlank()
            urgent.report(caseId, it.urgent, languageOf(caseId), fresh = raisedNow)
        }

    // ---- share ----
    fun activeShare(caseId: String): ShareInfo? = local.loadShare(caseId)

    suspend fun createShare(caseId: String): ShareInfo = api.createShare(caseId).also { local.saveShare(caseId, it) }

    suspend fun revokeShare(caseId: String, token: String) {
        try {
            api.revokeShare(caseId, token)
        } catch (e: ApiException) {
            if (e.error.code != ErrorCode.FORBIDDEN_NOT_FOUND) throw e
        }
        local.saveShare(caseId, null)
    }
}
