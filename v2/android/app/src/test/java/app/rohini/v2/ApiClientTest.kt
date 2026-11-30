package app.rohini.v2

import app.rohini.v2.data.api.*
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.SocketPolicy
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.ByteArrayInputStream
import java.util.concurrent.TimeUnit

class ApiClientTest {
    private lateinit var server: MockWebServer
    private lateinit var api: HttpRohiniApi
    private var expired = 0
    private var refreshResult: String? = null

    private val tokens = object : TokenSource {
        var token: String? = "tok1"
        override suspend fun accessToken() = token
        override suspend fun refresh(): String? { token = refreshResult; return refreshResult }
        override fun onSessionExpired() { expired++ }
    }

    @Before fun setUp() {
        server = MockWebServer().also { it.start() }
        api = HttpRohiniApi(server.url("/").toString(), tokens, allowCleartext = true)
    }

    @After fun tearDown() = server.shutdown()

    private fun json(body: String, code: Int = 200) = MockResponse().setResponseCode(code).setHeader("Content-Type", "application/json").setBody(body)
    private fun <T> run(f: suspend () -> T): T = runBlocking { f() }
    private val caseJson = """{"id":"c1","language":"en","state":"created","record_version":1,"document_count":0,"created_at":"t","urgent":null,"extra":1}"""

    @Test fun health_noAuthHeader() {
        server.enqueue(json("""{"status":"ok","version":"1"}"""))
        assertEquals("ok", run { api.health() }.status)
        val r = server.takeRequest()
        assertEquals("/v1/health", r.path); assertNull(r.getHeader("Authorization"))
    }

    @Test fun createCase_postsLanguage_withBearer() {
        server.enqueue(json(caseJson))
        val c = run { api.createCase("hinglish") }
        assertEquals("c1", c.id)
        val r = server.takeRequest()
        assertEquals("POST", r.method); assertEquals("/v1/cases", r.path)
        assertEquals("Bearer tok1", r.getHeader("Authorization"))
        assertEquals("""{"language":"hinglish"}""", r.body.readUtf8())
    }

    @Test fun listAndGetCase_parseUrgent() {
        server.enqueue(json("[" + caseJson.replace("\"urgent\":null", "\"urgent\":{\"active\":true,\"message\":\"m\",\"rule_id\":\"r\"}") + "]"))
        val l = run { api.listCases() }
        assertEquals(true, l[0].urgent?.active); assertEquals("r", l[0].urgent?.ruleId)
        server.enqueue(json(caseJson))
        assertEquals("c1", run { api.getCase("c1") }.id)
        assertEquals("/v1/cases", server.takeRequest().path); assertEquals("/v1/cases/c1", server.takeRequest().path)
    }

    @Test fun deleteCase_and_deleteDocument_204() {
        server.enqueue(MockResponse().setResponseCode(204)); server.enqueue(MockResponse().setResponseCode(204))
        run { api.deleteCase("c1"); api.deleteDocument("c1", "d9") }
        val a = server.takeRequest(); val b = server.takeRequest()
        assertEquals("DELETE", a.method); assertEquals("/v1/cases/c1", a.path)
        assertEquals("DELETE", b.method); assertEquals("/v1/cases/c1/documents/d9", b.path)
    }

    @Test fun uploadDocument_multipartFile() {
        server.enqueue(json("""{"id":"d1","name":"a.pdf","mime":"application/pdf","pages":2,"status":"queued","scan_quality":"poor"}"""))
        val bytes = "hello".toByteArray()
        val d = run { api.uploadDocument("c1", UploadFile("a.pdf", "application/pdf", bytes.size.toLong()) { ByteArrayInputStream(bytes) }) }
        assertEquals("poor", d.scanQuality)
        val r = server.takeRequest()
        assertEquals("/v1/cases/c1/documents", r.path)
        assertTrue(r.getHeader("Content-Type")!!.startsWith("multipart/form-data"))
        val body = r.body.readUtf8()
        assertTrue(body.contains("name=\"file\"; filename=\"a.pdf\"")); assertTrue(body.contains("hello"))
    }

    @Test fun analyze_status_facts_patch() {
        server.enqueue(json("""{"run_id":"r1"}""", 202))
        server.enqueue(json("""{"state":"analyzing","elapsed_s":5,"review_running":true,"steps":[{"name":"reading","status":"done","ms":10},{"name":"verify","status":"skipped"}],"urgent":null,"message_key":"k"}"""))
        server.enqueue(json("""[{"id":"f1","kind":"lab","name":"Hb","value":"11","unit":"g/dL","ref_range":"12-15","date":"d","status":"uncertain","confidence":0.5,"source":{"document_id":"d1","page":1,"exact_text":"x"}}]"""))
        server.enqueue(json("""{"record_version":3}"""))
        assertEquals("r1", run { api.analyze("c1", "my goal") }.runId)
        val s = run { api.status("c1") }
        assertEquals("skipped", s.steps[1].status); assertTrue(s.reviewRunning)
        assertEquals("Hb", run { api.facts("c1") }[0].name)
        assertEquals(3, run { api.patchFact("c1", "f1", FactPatch("correct", name = "Hb", value = "12")) }.recordVersion)
        assertEquals("""{"goal_text":"my goal"}""", server.takeRequest().body.readUtf8())
        assertEquals("/v1/cases/c1/status", server.takeRequest().path)
        assertEquals("/v1/cases/c1/facts", server.takeRequest().path)
        val p = server.takeRequest()
        assertEquals("PATCH", p.method); assertEquals("/v1/cases/c1/facts/f1", p.path)
        assertEquals("""{"action":"correct","name":"Hb","value":"12"}""", p.body.readUtf8())
    }

    @Test fun analyze_blankGoalOmitted() {
        server.enqueue(json("""{"run_id":"r1"}""", 202))
        run { api.analyze("c1", "  ") }
        assertEquals("{}", server.takeRequest().body.readUtf8())
    }

    @Test fun questions_answers_retry() {
        server.enqueue(json("""[{"id":"q1","text":"t","why":"w","type":"multi","choices":[{"id":"a","label":"A"}],"allow_skip":true}]"""))
        server.enqueue(MockResponse().setResponseCode(202)); server.enqueue(MockResponse().setResponseCode(202))
        assertEquals("multi", run { api.questions("c1") }[0].type)
        run {
            api.submitAnswers("c1", listOf(AnswerItem("q1", choiceIds = listOf("a")), AnswerItem("q2", skipped = true)))
            api.retry("c1")
        }
        server.takeRequest()
        val a = server.takeRequest()
        assertEquals("/v1/cases/c1/answers", a.path)
        assertEquals("""{"answers":[{"question_id":"q1","choice_ids":["a"],"skipped":false},{"question_id":"q2","skipped":true}]}""", a.body.readUtf8())
        assertEquals("/v1/cases/c1/retry", server.takeRequest().path)
    }

    private val resultJson = """{"case_version":2,"language":"en","completeness":"incomplete","disclaimer":"d","screen_note":"n",
      "sections":[{"id":"attention","title":"T","summary":"S","items":[{"id":"i1","text":"x","detail":null,"source_fact_ids":["f1"]}]}],
      "top_questions":[{"id":"t1","text":"q","why_ask":"w","source_fact_ids":[],"could_change":"tests"}],
      "next_steps":[{"id":"n1","text":"s"}],"sources":[{"fact_id":"f1","document_id":"d1","page":2,"exact_text":"e"}],"urgent":null}"""

    @Test fun result_parses_and_409_maps() {
        server.enqueue(json(resultJson))
        val r = run { api.result("c1") }
        assertEquals("incomplete", r.completeness); assertEquals("tests", r.topQuestions[0].couldChange); assertEquals(2, r.sources[0].page)
        server.enqueue(json("""{"error":{"code":"case_not_ready","message_key":"err_case_not_ready","retry_after_s":null}}""", 409))
        val e = runCatching { run { api.result("c1") } }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.CASE_NOT_READY, e.error.code)
    }

    @Test fun chat_share_revoke_sharedResult() {
        server.enqueue(json("""{"answer":"a","source_fact_ids":["f1"],"refused":true,"urgent":{"active":true,"message":"m","rule_id":"r"}}"""))
        server.enqueue(json("""{"token":"tk","url":"https://u/tk","expires_at":"2030"}""", 201))
        server.enqueue(MockResponse().setResponseCode(204))
        server.enqueue(json(resultJson))
        val c = run { api.chat("c1", "hi") }
        assertTrue(c.refused); assertEquals(true, c.urgent?.active)
        assertEquals("tk", run { api.createShare("c1") }.token)
        run { api.revokeShare("c1", "tk") }
        run { api.sharedResult("tk") }
        assertEquals("""{"message":"hi"}""", server.takeRequest().body.readUtf8())
        assertEquals("/v1/cases/c1/share", server.takeRequest().path)
        val rv = server.takeRequest(); assertEquals("DELETE", rv.method); assertEquals("/v1/cases/c1/share/tk", rv.path)
        val sh = server.takeRequest(); assertEquals("/v1/share/tk", sh.path); assertNull(sh.getHeader("Authorization"))
    }

    @Test fun errorMapping_everyContractCode() {
        for (c in ErrorCode.entries.filter { it.wire != "no_network" && it.wire != "timeout" && it.wire != "unknown" }) {
            server.enqueue(json("""{"error":{"code":"${c.wire}","message_key":"err_${c.wire}","retry_after_s":7}}""", 400))
            val e = runCatching { run { api.listCases() } }.exceptionOrNull() as ApiException
            assertEquals(c, e.error.code); assertEquals(7, e.error.retryAfterS)
        }
    }

    @Test fun errorMapping_fallbackByStatus() {
        assertEquals(ErrorCode.FORBIDDEN_NOT_FOUND, mapHttpError(404, "").code)
        assertEquals(ErrorCode.RATE_LIMITED, mapHttpError(429, "not json", 12).code)
        assertEquals(12, mapHttpError(429, "not json", 12).retryAfterS)
        assertEquals(ErrorCode.UNKNOWN, mapHttpError(500, null).code)
        assertEquals(ErrorCode.UNAUTHORIZED, mapHttpError(401, null).code)
    }

    @Test fun unauthorized_refreshesOnceThenRetries() {
        refreshResult = "tok2"
        server.enqueue(MockResponse().setResponseCode(401)); server.enqueue(json("[]"))
        assertEquals(0, run { api.listCases() }.size)
        server.takeRequest()
        assertEquals("Bearer tok2", server.takeRequest().getHeader("Authorization"))
        assertEquals(0, expired)
    }

    @Test fun unauthorized_afterFailedRefresh_expiresSession() {
        refreshResult = null
        server.enqueue(MockResponse().setResponseCode(401))
        val e = runCatching { run { api.listCases() } }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.UNAUTHORIZED, e.error.code); assertEquals(1, expired)
    }

    @Test fun noToken_isUnauthorizedWithoutRequest() {
        tokens.token = null
        val e = runCatching { run { api.listCases() } }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.UNAUTHORIZED, e.error.code); assertEquals(0, server.requestCount)
    }

    @Test fun connectionFailure_isNoNetwork() {
        server.enqueue(MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AT_START))
        val e = runCatching { run { api.listCases() } }.exceptionOrNull() as ApiException
        assertTrue(e.error.isConnectivity)
    }

    @Test fun slowServer_isTimeout() {
        val fast = okhttp3.OkHttpClient.Builder().readTimeout(200, TimeUnit.MILLISECONDS).retryOnConnectionFailure(false).build()
        val a = HttpRohiniApi(server.url("/").toString(), tokens, fast, true)
        server.enqueue(MockResponse().setBodyDelay(2, TimeUnit.SECONDS).setBody("[]"))
        val e = runCatching { run { a.listCases() } }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.TIMEOUT, e.error.code)
    }

    @Test fun baseUrlWithV1Suffix_notDoubled() {
        val a = HttpRohiniApi(server.url("/v1/").toString(), tokens, allowCleartext = true)
        server.enqueue(json("[]"))
        run { a.listCases() }
        assertEquals("/v1/cases", server.takeRequest().path)
    }
}
