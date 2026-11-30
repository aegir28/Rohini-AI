package app.rohini.v2

import app.rohini.v2.data.api.*
import app.rohini.v2.data.crypto.AesGcmAead
import app.rohini.v2.data.crypto.SecureCache
import app.rohini.v2.data.local.LocalState
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.data.repo.Connectivity
import app.rohini.v2.domain.FixedTexts
import app.rohini.v2.domain.UrgentTracker
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.io.File
import java.nio.file.Files

class FakeConnectivity(initial: Boolean = true) : Connectivity {
    val flow = MutableStateFlow(initial)
    override val online: StateFlow<Boolean> get() = flow
}

fun fail(code: ErrorCode, http: Int? = null) = ApiException(AppError(code, http))

/** Scriptable API: set the lambdas you need; anything else throws UNKNOWN. */
open class FakeApi : RohiniApi {
    var listCases: suspend () -> List<Case> = { throw fail(ErrorCode.UNKNOWN) }
    var getCase: suspend (String) -> Case = { throw fail(ErrorCode.UNKNOWN) }
    var createCase: suspend (String) -> Case = { throw fail(ErrorCode.UNKNOWN) }
    var deleteCase: suspend (String) -> Unit = { }
    var upload: suspend (String, UploadFile) -> Document = { _, f -> Document("d-${f.name}", f.name, f.mime, 1, "read") }
    var deleteDocument: suspend (String, String) -> Unit = { _, _ -> }
    var analyze: suspend (String, String?) -> RunId = { _, _ -> RunId("r1") }
    var status: suspend (String) -> Status = { throw fail(ErrorCode.UNKNOWN) }
    var facts: suspend (String) -> List<Fact> = { emptyList() }
    var patchFact: suspend (String, String, FactPatch) -> RecordVersion = { _, _, _ -> RecordVersion(2) }
    var questions: suspend (String) -> List<Question> = { emptyList() }
    var submitAnswers: suspend (String, List<AnswerItem>) -> Unit = { _, _ -> }
    var result: suspend (String) -> Result = { throw fail(ErrorCode.CASE_NOT_READY, 409) }
    var retry: suspend (String) -> Unit = { }
    var chat: suspend (String, String) -> ChatReply = { _, _ -> ChatReply("ok") }
    var createShare: suspend (String) -> ShareInfo = { ShareInfo("tok", "https://x/s/tok", "2030-01-01T00:00:00Z") }
    var revokeShare: suspend (String, String) -> Unit = { _, _ -> }
    val calls = mutableListOf<String>()
    val docs = mutableListOf<Document>()
    var documents: suspend (String) -> List<Document> = { docs.toList() }

    override suspend fun health() = Health("ok", "t")
    override suspend fun createCase(language: String) = createCase.invoke(language).also { calls += "createCase" }
    override suspend fun listCases() = listCases.invoke().also { calls += "listCases" }
    override suspend fun getCase(id: String) = getCase.invoke(id).also { calls += "getCase" }
    override suspend fun deleteCase(id: String) { calls += "deleteCase"; deleteCase.invoke(id) }
    override suspend fun uploadDocument(caseId: String, file: UploadFile) = upload.invoke(caseId, file).also { calls += "upload"; docs += it }
    override suspend fun documents(caseId: String) = documents.invoke(caseId).also { calls += "documents" }
    override suspend fun deleteDocument(caseId: String, docId: String) { calls += "deleteDocument"; deleteDocument.invoke(caseId, docId); docs.removeAll { it.id == docId } }
    override suspend fun analyze(caseId: String, goalText: String?) = analyze.invoke(caseId, goalText).also { calls += "analyze" }
    override suspend fun status(caseId: String) = status.invoke(caseId).also { calls += "status" }
    override suspend fun facts(caseId: String) = facts.invoke(caseId).also { calls += "facts" }
    override suspend fun patchFact(caseId: String, factId: String, patch: FactPatch) =
        patchFact.invoke(caseId, factId, patch).also { calls += "patchFact" }
    override suspend fun questions(caseId: String) = questions.invoke(caseId).also { calls += "questions" }
    override suspend fun submitAnswers(caseId: String, answers: List<AnswerItem>) { calls += "submitAnswers"; submitAnswers.invoke(caseId, answers) }
    override suspend fun result(caseId: String) = result.invoke(caseId).also { calls += "result" }
    override suspend fun retry(caseId: String) { calls += "retry"; retry.invoke(caseId) }
    override suspend fun chat(caseId: String, message: String) = chat.invoke(caseId, message).also { calls += "chat" }
    override suspend fun createShare(caseId: String) = createShare.invoke(caseId).also { calls += "createShare" }
    override suspend fun revokeShare(caseId: String, token: String) { calls += "revokeShare"; revokeShare.invoke(caseId, token) }
    override suspend fun sharedResult(token: String) = result.invoke(token)
}

class TestEnv(val dir: File = Files.createTempDirectory("rohini-test").toFile()) {
    val cache = SecureCache(File(dir, "c"), AesGcmAead(AesGcmAead.randomKey()))
    val local = LocalState(cache)
    val fixed = FixedTexts.parse(File("src/main/assets/fixed_texts.json").readText())
    val urgent = UrgentTracker(local, fixed)
    val api = FakeApi()
    val repo = CaseRepository(api, local, urgent, nowIso = { "2026-01-02T03:04:05Z" })
    val net = FakeConnectivity()
}

fun case(id: String = "c1", state: String = "created", urgent: Urgent? = null, lang: String = "en") =
    Case(id, lang, state, 1, 0, "2026-01-01T00:00:00Z", urgent)

fun fact(id: String, status: String = "uncertain", name: String = "Hb") =
    Fact(id, "lab", name, "11.2", "g/dL", "12-15", "2026-01-01", status, 0.8, FactSource("doc1", 1, "Hb 11.2"))

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(val dispatcher: TestDispatcher = StandardTestDispatcher()) : TestWatcher() {
    override fun starting(description: Description) = Dispatchers.setMain(dispatcher)
    override fun finished(description: Description) = Dispatchers.resetMain()
}
