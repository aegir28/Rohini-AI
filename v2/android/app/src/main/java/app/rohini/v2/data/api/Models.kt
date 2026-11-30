package app.rohini.v2.data.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.KSerializer
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonDecoder
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull

/** Wire models for API contract v1 (v2/docs/05-api-contract.md). Unknown fields are ignored. */
val ApiJson: Json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    coerceInputValues = true
    encodeDefaults = true
}

/** The backend sends elapsed seconds as a number with decimals (e.g. 0.036); the contract says int. Accept both. */
object LenientIntSerializer : KSerializer<Int> {
    override val descriptor = PrimitiveSerialDescriptor("LenientInt", PrimitiveKind.INT)
    override fun deserialize(decoder: Decoder): Int {
        val el = (decoder as JsonDecoder).decodeJsonElement()
        return (el as? JsonPrimitive)?.doubleOrNull?.toInt() ?: 0
    }
    override fun serialize(encoder: Encoder, value: Int) = encoder.encodeInt(value)
}

@Serializable
data class Urgent(
    /** Fail safe: an urgent object that omits `active` (or sends null) is ACTIVE. Only an explicit `false` turns it off. */
    val active: Boolean = true,
    val message: String = "",
    @SerialName("rule_id") val ruleId: String? = null,
)

@Serializable
data class Case(
    val id: String,
    val language: String = "en",
    val state: String = "created",
    @SerialName("record_version") val recordVersion: Int = 0,
    @SerialName("document_count") val documentCount: Int = 0,
    @SerialName("created_at") val createdAt: String = "",
    val urgent: Urgent? = null,
)

@Serializable
data class Document(
    val id: String,
    val name: String = "",
    val mime: String = "",
    val pages: Int? = null,
    val status: String = "queued",
    @SerialName("scan_quality") val scanQuality: String? = null,
)

@Serializable
data class Step(val name: String, val status: String = "pending", val ms: Long? = null)

@Serializable
data class Status(
    val state: String,
    @SerialName("elapsed_s") @Serializable(with = LenientIntSerializer::class) val elapsedS: Int = 0,
    @SerialName("review_running") val reviewRunning: Boolean = false,
    val steps: List<Step> = emptyList(),
    val urgent: Urgent? = null,
    @SerialName("message_key") val messageKey: String? = null,
)

@Serializable
data class FactSource(
    @SerialName("document_id") val documentId: String = "",
    val page: Int? = null,
    @SerialName("exact_text") val exactText: String = "",
    @SerialName("document_name") val documentName: String? = null,
    @SerialName("extraction_method") val extractionMethod: String? = null,
)

@Serializable
data class Fact(
    val id: String,
    val kind: String = "",
    val name: String = "",
    val value: String = "",
    val unit: String? = null,
    @SerialName("ref_range") val refRange: String? = null,
    val date: String? = null,
    val status: String = "uncertain",
    val confidence: Double? = null,
    val source: FactSource? = null,
)

@Serializable
data class Choice(val id: String, val label: String)

@Serializable
data class Question(
    val id: String,
    val text: String,
    val why: String = "",
    val type: String = "text",
    val choices: List<Choice> = emptyList(),
    @SerialName("allow_skip") val allowSkip: Boolean = true,
)

@Serializable
data class ResultItem(
    val id: String,
    val text: String,
    val detail: String? = null,
    @SerialName("source_fact_ids") val sourceFactIds: List<String> = emptyList(),
    /** "model" (written by a model and verified) or "code_note" (fixed text written by code: a system note, not a finding). */
    val kind: String = "model",
) {
    val isCodeNote: Boolean get() = kind == "code_note"
}

@Serializable
data class Section(
    val id: String,
    val title: String = "",
    val summary: String = "",
    val items: List<ResultItem> = emptyList(),
)

@Serializable
data class TopQuestion(
    val id: String,
    val text: String,
    @SerialName("why_ask") val whyAsk: String = "",
    @SerialName("source_fact_ids") val sourceFactIds: List<String> = emptyList(),
    @SerialName("could_change") val couldChange: String? = null,
)

@Serializable
data class NextStep(val id: String, val text: String)

@Serializable
data class SourceRef(
    @SerialName("fact_id") val factId: String = "",
    @SerialName("document_id") val documentId: String = "",
    val page: Int? = null,
    @SerialName("exact_text") val exactText: String = "",
    @SerialName("document_name") val documentName: String? = null,
    @SerialName("extraction_method") val extractionMethod: String? = null,
)

@Serializable
data class Result(
    @SerialName("case_version") val caseVersion: Int = 0,
    val language: String = "en",
    val completeness: String = "complete",
    val disclaimer: String = "",
    @SerialName("screen_note") val screenNote: String = "",
    val sections: List<Section> = emptyList(),
    @SerialName("top_questions") val topQuestions: List<TopQuestion> = emptyList(),
    @SerialName("next_steps") val nextSteps: List<NextStep> = emptyList(),
    val sources: List<SourceRef> = emptyList(),
    val urgent: Urgent? = null,
)

@Serializable
data class ChatReply(
    val answer: String = "",
    @SerialName("source_fact_ids") val sourceFactIds: List<String> = emptyList(),
    val refused: Boolean = false,
    val urgent: Urgent? = null,
)

@Serializable
data class ShareInfo(
    val token: String,
    val url: String,
    @SerialName("expires_at") val expiresAt: String = "",
)

@Serializable
data class Health(val status: String = "", val version: String = "")

// --- request / small response bodies ---
@Serializable data class CreateCaseRequest(val language: String)
@Serializable data class AnalyzeRequest(@SerialName("goal_text") val goalText: String? = null)
@Serializable data class RunId(@SerialName("run_id") val runId: String = "")
@Serializable data class RecordVersion(@SerialName("record_version") val recordVersion: Int = 0)
@Serializable data class ChatRequest(val message: String)

@Serializable
data class FactPatch(
    val action: String,
    val name: String? = null,
    val value: String? = null,
    val unit: String? = null,
    val date: String? = null,
)

@Serializable
data class AnswerItem(
    @SerialName("question_id") val questionId: String,
    @SerialName("choice_ids") val choiceIds: List<String>? = null,
    val text: String? = null,
    val skipped: Boolean = false,
)

@Serializable data class AnswersRequest(val answers: List<AnswerItem>)

@Serializable
data class ErrorEnvelope(val error: ErrorBody? = null)

@Serializable
data class ErrorBody(
    val code: String = "",
    @SerialName("message_key") val messageKey: String? = null,
    @SerialName("retry_after_s") val retryAfterS: Int? = null,
)

/** Case states in contract order. */
object CaseStates {
    const val CREATED = "created"
    const val READING = "reading"
    const val FACTS_READY = "facts_ready"
    const val AWAITING_ANSWERS = "awaiting_answers"
    const val ANALYZING = "analyzing"
    const val COMPLETE = "complete"
    const val INCOMPLETE = "incomplete"
    const val FAILED = "failed"
}

object StepNames {
    val ordered = listOf(
        "upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen",
        "deep_review", "challenge", "verify", "ledger", "compose", "final_checks",
    )
}
