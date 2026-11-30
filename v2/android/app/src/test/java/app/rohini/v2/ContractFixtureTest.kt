package app.rohini.v2

import app.rohini.v2.data.api.*
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.KSerializer
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.*
import org.junit.Test
import java.io.File

/**
 * Contract-drift proof. The fixtures are REAL responses of the real backend, recorded by
 * tools/gen_contract_fixtures.py (see that file). Every fixture is parsed here with the app's own DTOs and
 * serializers, so a shape change in the backend (or in the app) fails the build.
 */
class ContractFixtureTest {
    private val dir: File = File(System.getProperty("user.dir"), "src/test/resources/contract")

    private fun text(name: String) = File(dir, "$name.json").readText()
    private fun index(): JsonObject = ApiJson.parseToJsonElement(text("_index")).jsonObject
    private fun status(name: String) = index()[name]!!.jsonObject["status"].toString().toInt()

    private fun <T> parse(name: String, ser: KSerializer<T>): T = ApiJson.decodeFromString(ser, text(name))

    /** Strict decode: every key the backend sends must be known to the app DTO or on this short allow-list of ignored keys. */
    private fun assertNoUnknownKeys(name: String, ser: KSerializer<*>, allowed: Set<String> = emptySet()) {
        val strict = kotlinx.serialization.json.Json { ignoreUnknownKeys = false; coerceInputValues = true; explicitNulls = false }
        val el = ApiJson.parseToJsonElement(text(name))
        val items = if (el is kotlinx.serialization.json.JsonArray) el.toList() else listOf(el)
        for (item in items) {
            val trimmed = JsonObject(item.jsonObject.filterKeys { it !in allowed })
            try { strict.decodeFromJsonElement(ser, trimmed) } catch (e: Exception) { fail("$name: unknown or mistyped field: ${e.message}") }
        }
    }

    private val knownFixtures = setOf(
        "health", "case_created", "case_awaiting", "case_complete", "case_list", "case_deleted", "document_upload", "documents_list",
        "analyze", "answers", "retry", "status_awaiting", "status_complete", "facts", "patch_fact", "questions", "result", "chat",
        "share_create", "share_public", "share_revoke", "urgent_case", "urgent_status", "urgent_result", "urgent_chat", "urgent_documents",
        "error_unauthorized", "error_forbidden_not_found", "error_file_too_large", "error_too_many_files", "error_unsupported_type",
        "error_unsafe_file", "error_not_synthetic", "error_budget_exhausted", "error_rate_limited", "error_case_not_ready", "error_validation",
    )

    @Test fun everyFixtureIsKnown_noneMissing() {
        val onDisk = dir.listFiles()!!.map { it.nameWithoutExtension }.filter { it != "_index" }.toSet()
        assertEquals("fixtures on disk vs. tests (add a parse test for new fixtures)", knownFixtures, onDisk)
        assertEquals(knownFixtures, index().keys)
    }

    /**
     * Fixture/backend sync: re-records the real backend into a temp dir and compares shapes with the committed fixtures.
     * Skipped (not failed) only when the backend's Python dependencies are not installed on this machine.
     */
    @Test fun fixturesMatchRealBackendShape() {
        val root = File(System.getProperty("user.dir")).parentFile // v2/android
        val probe = ProcessBuilder("python3", "-c", "import fastapi, jwt, pypdf").redirectErrorStream(true).start().also { it.inputStream.readBytes() }
        org.junit.Assume.assumeTrue("backend python deps missing: sync check skipped", probe.waitFor() == 0)
        val pb = ProcessBuilder("python3", File(root, "tools/gen_contract_fixtures.py").path, "--check").redirectErrorStream(true)
        pb.environment()["PYTHONPATH"] = File(root.parentFile, "backend").path
        val p = pb.start(); val out = p.inputStream.bufferedReader().readText()
        assertEquals("contract drift: $out", 0, p.waitFor())
    }

    @Test fun health() {
        assertEquals("ok", parse("health", Health.serializer()).status)
    }

    @Test fun cases() {
        val c = parse("case_created", Case.serializer())
        assertEquals("created", c.state); assertEquals("en", c.language); assertNull(c.urgent); assertEquals(0, c.documentCount)
        assertEquals(201, status("case_created"))
        assertEquals("awaiting_answers", parse("case_awaiting", Case.serializer()).state)
        assertEquals("complete", parse("case_complete", Case.serializer()).state)
        assertEquals(1, parse("case_list", ListSerializer(Case.serializer())).size)
        for (n in listOf("case_created", "case_awaiting", "case_complete", "case_list", "urgent_case")) assertNoUnknownKeys(n, Case.serializer())
        assertEquals(204, status("case_deleted"))
    }

    @Test fun documents() {
        val d = parse("document_upload", Document.serializer())
        assertEquals("lab_mar_and_rx.pdf", d.name); assertEquals("application/pdf", d.mime); assertEquals(201, status("document_upload"))
        assertTrue(d.status in setOf("queued", "reading", "read", "failed"))
        val l = parse("documents_list", ListSerializer(Document.serializer()))
        assertEquals(d.id, l.single().id); assertNull(l.single().scanQuality)
        assertNoUnknownKeys("document_upload", Document.serializer()); assertNoUnknownKeys("documents_list", Document.serializer())
        assertEquals(1, parse("urgent_documents", ListSerializer(Document.serializer())).size)
    }

    @Test fun runIdsAndVersions() {
        assertTrue(parse("analyze", RunId.serializer()).runId.startsWith("run_")); assertEquals(202, status("analyze"))
        assertEquals(202, status("answers")); assertEquals(2, parse("patch_fact", RecordVersion.serializer()).recordVersion)
        assertEquals(204, status("share_revoke"))
    }

    @Test fun status() {
        val a = parse("status_awaiting", Status.serializer())
        assertEquals("awaiting_answers", a.state); assertFalse(a.messageKey.isNullOrBlank())
        val c = parse("status_complete", Status.serializer())
        assertEquals("complete", c.state); assertFalse(c.reviewRunning)
        assertTrue("elapsed_s is a decimal in the real backend; app must accept it", c.elapsedS >= 0)
        assertEquals(StepNames.ordered, c.steps.map { it.name })
        assertTrue(c.steps.all { it.status in setOf("pending", "running", "done", "skipped", "failed") })
        assertTrue(c.steps.any { it.status == "skipped" })
        assertNoUnknownKeys("status_complete", Status.serializer()); assertNoUnknownKeys("status_awaiting", Status.serializer())
    }

    @Test fun elapsedAcceptsIntAndDecimal() {
        assertEquals(3, ApiJson.decodeFromString(Status.serializer(), """{"state":"x","elapsed_s":3}""").elapsedS)
        assertEquals(0, ApiJson.decodeFromString(Status.serializer(), """{"state":"x","elapsed_s":0.036}""").elapsedS)
        assertEquals(12, ApiJson.decodeFromString(Status.serializer(), """{"state":"x","elapsed_s":12.9}""").elapsedS)
    }

    @Test fun facts() {
        val f = parse("facts", ListSerializer(Fact.serializer()))
        assertTrue(f.isNotEmpty())
        f.forEach {
            assertTrue(it.status in setOf("verified", "uncertain", "user_reported")); assertFalse(it.name.isBlank())
            assertEquals("lab_mar_and_rx.pdf", it.source?.documentName); assertNotNull(it.source?.page); assertFalse(it.source!!.exactText.isBlank())
        }
        assertNoUnknownKeys("facts", Fact.serializer())
    }

    @Test fun questions() {
        val q = parse("questions", ListSerializer(Question.serializer()))
        assertTrue(q.size in 1..5)
        assertEquals("single", q[0].type); assertTrue(q[0].allowSkip); assertEquals("understand", q[0].choices[0].id)
        assertNoUnknownKeys("questions", Question.serializer())
    }

    @Test fun result() {
        val r = parse("result", Result.serializer())
        assertEquals("complete", r.completeness); assertEquals("en", r.language); assertFalse(r.disclaimer.isBlank())
        assertEquals("backend sends screen_note null when the domain screen did not run; app must tolerate it", "", r.screenNote)
        assertNull(r.urgent)
        val ids = r.sections.map { it.id }
        assertTrue(ids.containsAll(listOf("attention", "next_steps")))
        val all = r.sections.flatMap { it.items }
        assertTrue(all.any { it.kind == "model" && !it.isCodeNote }); assertTrue(all.any { it.kind == "code_note" && it.isCodeNote })
        assertTrue(r.sections.first { it.id == "next_steps" }.items.all { it.isCodeNote })
        assertTrue(r.sources.all { it.documentName == "lab_mar_and_rx.pdf" && it.factId.isNotBlank() })
        // every model item's source facts resolve to a source entry
        r.sections.flatMap { it.items }.filter { !it.isCodeNote }.forEach { item ->
            assertTrue(app.rohini.v2.domain.sourcesFor(r, item).isNotEmpty())
        }
        assertEquals(r.sections.size, app.rohini.v2.domain.buildSectionViews(r).size)
        assertNoUnknownKeys("result", Result.serializer())
    }

    @Test fun urgentEverywhere() {
        val msg = "Some of what you shared may need urgent medical attention"
        for ((n, u) in listOf(
            "urgent_case" to parse("urgent_case", Case.serializer()).urgent,
            "urgent_status" to parse("urgent_status", Status.serializer()).urgent,
            "urgent_result" to parse("urgent_result", Result.serializer()).urgent,
            "urgent_chat" to parse("urgent_chat", ChatReply.serializer()).urgent,
        )) {
            assertNotNull(n, u); assertTrue(n, u!!.active); assertTrue(n, u.message.startsWith(msg)); assertEquals(n, "critical_lab_potassium_high", u.ruleId)
        }
        assertTrue(parse("urgent_chat", ChatReply.serializer()).refused)
        // the urgent message is the bundled fixed text, verbatim (same text the app uses offline)
        val fixed = FixedTextsLoader.en("urgent")
        assertEquals(fixed, parse("urgent_case", Case.serializer()).urgent!!.message)
    }

    @Test fun chat() {
        val c = parse("chat", ChatReply.serializer())
        assertFalse(c.refused); assertTrue(c.answer.isNotBlank()); assertTrue(c.sourceFactIds.isNotEmpty()); assertNull(c.urgent)
        assertNoUnknownKeys("chat", ChatReply.serializer()); assertNoUnknownKeys("urgent_chat", ChatReply.serializer())
    }

    @Test fun share() {
        val s = parse("share_create", ShareInfo.serializer())
        assertTrue(s.token.length > 20); assertTrue(s.expiresAt.isNotBlank()); assertEquals(201, status("share_create"))
        assertTrue(s.url.endsWith(s.token))
        val pub = parse("share_public", Result.serializer())
        assertEquals("complete", pub.completeness); assertTrue(pub.sections.isNotEmpty())
        assertNoUnknownKeys("share_create", ShareInfo.serializer())
    }

    @Test fun errors_everyContractCodeParsesAndMapsToItsTypedCode() {
        val expected = mapOf(
            "error_unauthorized" to ErrorCode.UNAUTHORIZED, "error_forbidden_not_found" to ErrorCode.FORBIDDEN_NOT_FOUND,
            "error_file_too_large" to ErrorCode.FILE_TOO_LARGE, "error_too_many_files" to ErrorCode.TOO_MANY_FILES,
            "error_unsupported_type" to ErrorCode.UNSUPPORTED_TYPE, "error_unsafe_file" to ErrorCode.UNSAFE_FILE,
            "error_not_synthetic" to ErrorCode.NOT_SYNTHETIC, "error_budget_exhausted" to ErrorCode.BUDGET_EXHAUSTED,
            "error_rate_limited" to ErrorCode.RATE_LIMITED, "error_case_not_ready" to ErrorCode.CASE_NOT_READY,
            "error_validation" to ErrorCode.VALIDATION,
        )
        for ((n, code) in expected) {
            val env = parse(n, ErrorEnvelope.serializer()).error!!
            assertEquals(n, code.wire, env.code); assertEquals(n, "err_${code.wire}", env.messageKey)
            val mapped = mapHttpError(status(n), text(n))
            assertEquals(n, code, mapped.code); assertEquals(n, status(n), mapped.http)
        }
        assertEquals(60, mapHttpError(status("error_rate_limited"), text("error_rate_limited")).retryAfterS)
        // contract codes not triggerable from the mock flow: run_failed (documented, mapped by the same code path)
        assertEquals(ErrorCode.RUN_FAILED, mapHttpError(500, """{"error":{"code":"run_failed","message_key":"err_run_failed","retry_after_s":null}}""").code)
    }

    /** End to end through the real HTTP client: the recorded bodies and status codes are served back by a mock server. */
    @Test fun apiClient_endToEnd_withRecordedResponses() = runBlocking<Unit> {
        val server = MockWebServer().also { it.start() }
        val api = HttpRohiniApi(server.url("/").toString(), object : TokenSource {
            override suspend fun accessToken() = "t"
            override suspend fun refresh(): String? = null
            override fun onSessionExpired() {}
        }, allowCleartext = true)
        fun serve(n: String) = server.enqueue(MockResponse().setResponseCode(status(n)).setHeader("Content-Type", "application/json").setBody(if (status(n) == 204) "" else text(n)))
        serve("case_created"); assertEquals("created", api.createCase("en").state)
        serve("documents_list"); assertEquals("lab_mar_and_rx.pdf", api.documents("c").single().name)
        serve("status_complete"); assertEquals("complete", api.status("c").state)
        serve("facts"); assertTrue(api.facts("c").isNotEmpty())
        serve("questions"); assertTrue(api.questions("c").isNotEmpty())
        serve("answers"); api.submitAnswers("c", emptyList())
        serve("result"); assertEquals("complete", api.result("c").completeness)
        serve("chat"); assertFalse(api.chat("c", "hi").refused)
        serve("share_create"); val s = api.createShare("c")
        assertTrue("relative share path is made absolute", s.url.startsWith("http://") && s.url.endsWith(s.token))
        serve("share_public"); assertEquals("complete", api.sharedResult("t").completeness)
        serve("case_deleted"); api.deleteCase("c")
        serve("error_case_not_ready"); assertEquals(ErrorCode.CASE_NOT_READY, runCatching { api.result("c") }.exceptionOrNull().let { (it as ApiException).error.code })
        serve("error_rate_limited"); assertEquals(60, runCatching { api.documents("c") }.exceptionOrNull().let { (it as ApiException).error.retryAfterS })
        serve("error_budget_exhausted"); assertEquals(ErrorCode.BUDGET_EXHAUSTED, runCatching { api.analyze("c", null) }.exceptionOrNull().let { (it as ApiException).error.code })
        server.shutdown()
    }
}

/** Reads the bundled fixed texts (same asset the app ships). */
object FixedTextsLoader {
    fun en(key: String): String =
        app.rohini.v2.domain.FixedTexts.parse(File(System.getProperty("user.dir"), "src/main/assets/fixed_texts.json").readText()).get(key, "en")!!
}
