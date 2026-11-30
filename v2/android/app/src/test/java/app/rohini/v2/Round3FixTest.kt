package app.rohini.v2

import app.rohini.v2.data.api.*
import app.rohini.v2.data.auth.AuthBackend
import app.rohini.v2.data.auth.Session
import app.rohini.v2.data.auth.SessionManager
import app.rohini.v2.data.local.InMemoryPrefs
import app.rohini.v2.data.local.SettingsStore
import app.rohini.v2.data.repo.CaseRepository
import app.rohini.v2.domain.UrgentTracker
import app.rohini.v2.vm.*
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import java.io.ByteArrayInputStream

/** Regression tests for review 3 part B (Android). */
@OptIn(ExperimentalCoroutinesApi::class)
class Round3FixTest {
    @get:Rule val main = MainDispatcherRule()

    // ---- B-M1: a NEW alarm shows the full screen again ----
    @Test fun newRuleId_afterContinue_showsFullScreenAgain() {
        val e = TestEnv()
        e.urgent.report("c1", Urgent(true, "chest", "chest_pain_red_flag"), "en")
        e.urgent.acknowledge("c1")
        assertTrue(e.urgent.entries.value["c1"]!!.acknowledged)
        e.urgent.report("c1", Urgent(true, "self harm text", "self_harm"), "en") // new alarm, e.g. from chat
        val entry = e.urgent.entries.value["c1"]!!
        assertFalse("a new rule id must not inherit the old acknowledgement", entry.acknowledged)
        assertEquals("self harm text", entry.message)
        e.urgent.acknowledge("c1")
        e.urgent.report("c1", Urgent(true, "chest", "chest_pain_red_flag"), "en") // old alarm again: already read
        assertTrue(e.urgent.entries.value["c1"]!!.acknowledged)
    }

    @Test fun sameAlarmPolled_staysAcknowledged_acksSurviveRestart() {
        val e = TestEnv()
        e.urgent.report("c1", Urgent(true, "m", "r1"), "en"); e.urgent.acknowledge("c1")
        e.urgent.report("c1", Urgent(true, "m", "r1"), "en")
        assertTrue(e.urgent.entries.value["c1"]!!.acknowledged)
        val again = UrgentTracker(e.local, e.fixed); again.report("c1", Urgent(true, "m", "r1"), "en")
        assertTrue(again.entries.value["c1"]!!.acknowledged)
        again.report("c1", Urgent(true, "m", "r2"), "en")
        assertFalse(again.entries.value["c1"]!!.acknowledged)
    }

    @Test fun chatReplyThatIsTheUrgentMessage_isFreshEvenForSameRule() = runBlocking<Unit> {
        val e = TestEnv()
        e.urgent.report("c1", Urgent(true, "U", "r1"), "en"); e.urgent.acknowledge("c1")
        e.api.chat = { _, _ -> ChatReply("normal answer", urgent = Urgent(true, "U", "r1")) } // sticky flag on a normal reply
        e.repo.chat("c1", "hi")
        assertTrue(e.urgent.entries.value["c1"]!!.acknowledged)
        e.api.chat = { _, _ -> ChatReply("U", refused = true, urgent = Urgent(true, "U", "r1")) } // alarm raised now
        e.repo.chat("c1", "I want to hurt myself")
        assertFalse(e.urgent.entries.value["c1"]!!.acknowledged)
    }

    // ---- B-L1 / B-L2 ----
    @Test fun urgentWithoutActive_isActive_failSafe() {
        assertTrue(ApiJson.decodeFromString(Urgent.serializer(), """{"message":"m"}""").active)
        assertTrue(ApiJson.decodeFromString(Urgent.serializer(), """{"rule_id":"x","active":null}""").active)
        assertTrue(ApiJson.decodeFromString(Urgent.serializer(), """{}""").active)
        assertFalse(ApiJson.decodeFromString(Urgent.serializer(), """{"active":false}""").active)
        val c = ApiJson.decodeFromString(Case.serializer(), """{"id":"c","urgent":{"rule_id":"r1","message":"m"}}""")
        assertTrue(c.urgent!!.active)
        assertNull(ApiJson.decodeFromString(Case.serializer(), """{"id":"c","urgent":null}""").urgent)
    }

    @Test fun flagSecure_defaultsOn() {
        val s = SettingsStore(InMemoryPrefs())
        assertTrue(s.flagSecure)
        s.flagSecure = false; assertFalse(s.flagSecure)
    }

    // ---- B-M2: camera captures deleted after every upload outcome ----
    private fun picked(name: String, mime: String = "image/jpeg", size: Long = 10, onClean: () -> Unit) =
        PickedFile(name, mime, size, onClean) { ByteArrayInputStream(ByteArray(size.toInt())) }

    @Test fun capture_deletedAfterSuccess_failure_andClientRejection() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        var cleaned = 0
        vm.add(listOf(picked("ok.jpg") { cleaned++ })); advanceUntilIdle()
        assertEquals(1, cleaned)
        e.api.upload = { _, _ -> throw fail(ErrorCode.UNSAFE_FILE, 422) }
        vm.add(listOf(picked("bad.jpg") { cleaned++ })); advanceUntilIdle()
        assertEquals(2, cleaned)
        vm.add(listOf(picked("huge.jpg", size = 11L * 1024 * 1024) { cleaned++ })); advanceUntilIdle()
        assertEquals("client-side rejection also deletes the file", 3, cleaned)
        e.api.upload = { _, _ -> throw fail(ErrorCode.NO_NETWORK) }
        vm.add(listOf(picked("net.jpg") { cleaned++ })); advanceUntilIdle()
        assertEquals(4, cleaned)
    }

    @Test fun deleteCase_runsWipeHook() = runBlocking<Unit> {
        val e = TestEnv(); var wiped = 0
        val repo = CaseRepository(e.api, e.local, e.urgent, onWipe = { wiped++ })
        repo.deleteCase("c1")
        assertEquals(1, wiped)
    }

    // ---- B-L4: sign-out revokes shares and the Supabase session (best effort) ----
    @Test fun signOut_revokesSharesAndLogsOut_evenIfTheyFail_andAlwaysClears() = runBlocking<Unit> {
        val e = TestEnv()
        var loggedOutWith: String? = null
        val backend = object : AuthBackend {
            override suspend fun exchangeGoogleIdToken(idToken: String) = Session("acc", "ref", Long.MAX_VALUE, "u1")
            override suspend fun refresh(refreshToken: String) = throw fail(ErrorCode.UNAUTHORIZED)
            override suspend fun logout(accessToken: String) { loggedOutWith = accessToken }
        }
        val s = SessionManager(e.local, backend, { 1000 })
        s.signInWithGoogleIdToken("g")
        e.local.saveCases(listOf(case("c1"), case("c2")))
        e.local.saveShare("c1", ShareInfo("tok1", "https://x/tok1", "t"))
        val revoked = mutableListOf<String>()
        e.api.revokeShare = { _, t -> revoked += t; throw fail(ErrorCode.NO_NETWORK) }
        s.signOut(e.repo::revokeAllShares)
        assertEquals(listOf("tok1"), revoked); assertEquals("acc", loggedOutWith)
        assertTrue(e.cache.isEmpty()); assertNull(s.accessToken())
    }

    // ---- B-L6: release must use https; never crash on an empty URL ----
    @Test fun nonHttpsOrEmptyBaseUrl_failsWithTypedError_noRequest() = runBlocking<Unit> {
        val tokens = object : TokenSource {
            override suspend fun accessToken() = "t"
            override suspend fun refresh(): String? = null
            override fun onSessionExpired() {}
        }
        for (base in listOf("", "http://api.example.com", "not a url")) {
            val api = HttpRohiniApi(base, tokens) // allowCleartext = false (release)
            val ex = runCatching { api.listCases() }.exceptionOrNull() as ApiException
            assertEquals(base, ErrorCode.UNKNOWN, ex.error.code)
        }
        val local = HttpRohiniApi("http://10.0.2.2:8000", tokens, allowCleartext = true)
        // Debug (cleartext allowed): the address is accepted, so the result is a network-class error, never the
        // config error UNKNOWN. Whether an unreachable host fails fast (NO_NETWORK) or hangs (TIMEOUT) depends on the machine.
        val code = (runCatching { local.listCases() }.exceptionOrNull() as ApiException).error.code
        assertTrue(code.toString(), code == ErrorCode.NO_NETWORK || code == ErrorCode.TIMEOUT)
    }

    // ---- B-L7: polling backs off ----
    @Test fun pollDelay_backoffAndRetryAfter() {
        assertEquals(3000, nextPollDelayMs(3000, 0, null))
        assertEquals(6000, nextPollDelayMs(3000, 1, AppError(ErrorCode.NO_NETWORK)))
        assertEquals(12000, nextPollDelayMs(3000, 2, AppError(ErrorCode.TIMEOUT)))
        assertEquals(60000, nextPollDelayMs(3000, 9, AppError(ErrorCode.UNKNOWN)))
        assertEquals(45000, nextPollDelayMs(3000, 1, AppError(ErrorCode.RATE_LIMITED, 429, 45)))
        assertEquals(3000, nextPollDelayMs(3000, 1, AppError(ErrorCode.RATE_LIMITED, 429, 1)))
    }

    @Test fun progress_rateLimited_waitsRetryAfter_budgetExhausted_stops() = runTest(main.dispatcher) {
        val e = TestEnv(); var n = 0
        e.api.status = { n++; if (n == 1) throw ApiException(AppError(ErrorCode.RATE_LIMITED, 429, 20)) else Status("reading", 1, true) }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000)
        try {
            advanceTimeBy(10)
            assertEquals(1, n)
            advanceTimeBy(19_000); assertEquals("no request before retry_after_s", 1, n)
            advanceTimeBy(1_000); assertEquals("exactly one request once retry_after_s has passed", 2, n)
        } finally { vm.stopPolling() }
    }

    @Test fun progress_budgetExhausted_stopsPolling() = runTest(main.dispatcher) {
        val e2 = TestEnv(); var m = 0
        e2.api.status = { m++; throw fail(ErrorCode.BUDGET_EXHAUSTED, 402) }
        val vm2 = ProgressViewModel("c1", e2.repo, e2.net, pollMs = 1000); advanceTimeBy(30_000)
        assertEquals(1, m)
        vm2.stopPolling()
    }

    @Test fun progress_repeatedErrors_slowDown() = runTest(main.dispatcher) {
        val e = TestEnv(); var n = 0
        e.api.status = { n++; throw fail(ErrorCode.TIMEOUT) }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000); advanceTimeBy(30_000)
        assertTrue("backed off: only $n calls in 30 s", n <= 5)
        vm.stopPolling()
    }
}
