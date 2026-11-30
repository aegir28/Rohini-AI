package app.rohini.v2.data.local

import app.rohini.v2.data.api.ApiJson
import app.rohini.v2.data.api.Case
import app.rohini.v2.data.api.Document
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.FactPatch
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.ShareInfo
import app.rohini.v2.data.crypto.SecureCache
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.MapSerializer
import kotlinx.serialization.builtins.serializer

/** Non-sensitive settings (language, consent flag, screen-capture flag). Never holds patient content. */
interface SimplePrefs {
    fun getString(key: String): String?
    fun putString(key: String, value: String?)
    fun getBoolean(key: String, default: Boolean): Boolean
    fun putBoolean(key: String, value: Boolean)
}

class InMemoryPrefs : SimplePrefs {
    private val m = mutableMapOf<String, Any?>()
    override fun getString(key: String) = m[key] as? String
    override fun putString(key: String, value: String?) { m[key] = value }
    override fun getBoolean(key: String, default: Boolean) = m[key] as? Boolean ?: default
    override fun putBoolean(key: String, value: Boolean) { m[key] = value }
}

@Serializable
data class CachedResult(val result: Result, val savedAt: String)

@Serializable
data class DraftAnswer(
    val choiceIds: List<String> = emptyList(),
    val text: String = "",
    val skipped: Boolean = false,
)

/** Answers typed so far. An entry exists once the person has answered or skipped that question. */
@Serializable
data class AnswerDraft(val answers: Map<String, DraftAnswer> = emptyMap(), val index: Int = 0)

/** Where the person was, so a process restart can reopen the case (the screen itself is decided by server state). */
@Serializable
data class LastLocation(val caseId: String, val screen: String)

/** Decision on a fact that the server has (decided) or has not yet accepted (pending). */
@Serializable
data class FactDecision(val patch: FactPatch, val synced: Boolean)

/**
 * All case-related data kept on the phone. Everything goes through [SecureCache] (AES-GCM), so nothing readable is at
 * rest. [clearAll] is called on sign-out; [clearCase] on delete.
 */
class LocalState(private val cache: SecureCache) {
    private fun <T> put(key: String, ser: KSerializer<T>, v: T) = cache.putString(key, ApiJson.encodeToString(ser, v))
    private fun <T> get(key: String, ser: KSerializer<T>): T? =
        cache.getString(key)?.let { try { ApiJson.decodeFromString(ser, it) } catch (e: Exception) { cache.remove(key); null } }

    private fun k(caseId: String, part: String) = "case/$caseId/$part"

    // --- cases ---
    fun saveCases(list: List<Case>) = put("cases", ListSerializer(Case.serializer()), list)
    fun loadCases(): List<Case>? = get("cases", ListSerializer(Case.serializer()))
    fun saveCase(c: Case) = put(k(c.id, "case"), Case.serializer(), c)
    fun loadCase(id: String): Case? = get(k(id, "case"), Case.serializer())

    fun saveFacts(caseId: String, facts: List<Fact>) = put(k(caseId, "facts"), ListSerializer(Fact.serializer()), facts)
    fun loadFacts(caseId: String): List<Fact>? = get(k(caseId, "facts"), ListSerializer(Fact.serializer()))

    fun saveResult(caseId: String, r: CachedResult) = put(k(caseId, "result"), CachedResult.serializer(), r)
    fun loadResult(caseId: String): CachedResult? = get(k(caseId, "result"), CachedResult.serializer())

    fun saveDocuments(caseId: String, docs: List<Document>) = put(k(caseId, "docs"), ListSerializer(Document.serializer()), docs)
    fun loadDocuments(caseId: String): List<Document> = get(k(caseId, "docs"), ListSerializer(Document.serializer())) ?: emptyList()

    // --- drafts ---
    fun saveAnswerDraft(caseId: String, d: AnswerDraft) = put(k(caseId, "answers"), AnswerDraft.serializer(), d)
    fun loadAnswerDraft(caseId: String): AnswerDraft? = get(k(caseId, "answers"), AnswerDraft.serializer())
    fun clearAnswerDraft(caseId: String) = cache.remove(k(caseId, "answers"))

    fun saveGoalDraft(caseId: String, text: String) = put(k(caseId, "goal"), String.serializer(), text)
    fun loadGoalDraft(caseId: String): String = get(k(caseId, "goal"), String.serializer()).orEmpty()

    fun saveChatDraft(caseId: String, text: String) = put(k(caseId, "chatdraft"), String.serializer(), text)
    fun loadChatDraft(caseId: String): String = get(k(caseId, "chatdraft"), String.serializer()).orEmpty()

    // --- fact decisions ---
    fun saveDecisions(caseId: String, m: Map<String, FactDecision>) =
        put(k(caseId, "decisions"), MapSerializer(String.serializer(), FactDecision.serializer()), m)

    fun loadDecisions(caseId: String): Map<String, FactDecision> =
        get(k(caseId, "decisions"), MapSerializer(String.serializer(), FactDecision.serializer())) ?: emptyMap()

    // --- urgent acknowledgement (person pressed "continue") ---
    fun saveUrgentAcks(caseId: String, alarmKeys: Set<String>) =
        put(k(caseId, "urgentacks"), kotlinx.serialization.builtins.SetSerializer(String.serializer()), alarmKeys)
    fun loadUrgentAcks(caseId: String): Set<String> =
        get(k(caseId, "urgentacks"), kotlinx.serialization.builtins.SetSerializer(String.serializer())) ?: emptySet()

    // --- share ---
    fun saveShare(caseId: String, s: ShareInfo?) =
        if (s == null) cache.remove(k(caseId, "share")) else put(k(caseId, "share"), ShareInfo.serializer(), s)

    fun loadShare(caseId: String): ShareInfo? = get(k(caseId, "share"), ShareInfo.serializer())

    // --- restart restore ---
    fun saveLocation(l: LastLocation?) = if (l == null) cache.remove("location") else put("location", LastLocation.serializer(), l)
    fun loadLocation(): LastLocation? = get("location", LastLocation.serializer())

    // --- session (tokens) ---
    fun saveSession(raw: String) = cache.putString("session", raw)
    fun loadSession(): String? = cache.getString("session")

    fun removeCaseFromList(caseId: String) {
        loadCases()?.let { list -> saveCases(list.filter { it.id != caseId }) }
    }

    fun clearCase(caseId: String) {
        listOf("case", "facts", "result", "docs", "answers", "goal", "chatdraft", "decisions", "urgentacks", "share")
            .forEach { cache.remove(k(caseId, it)) }
        removeCaseFromList(caseId)
        if (loadLocation()?.caseId == caseId) saveLocation(null)
    }

    /** Sign-out: everything on the phone that came from the account. */
    fun clearAll() = cache.clearAll()
}
