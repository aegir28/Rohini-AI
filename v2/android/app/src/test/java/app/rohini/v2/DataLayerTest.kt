package app.rohini.v2

import app.rohini.v2.data.api.*
import app.rohini.v2.data.auth.AuthBackend
import app.rohini.v2.data.auth.AuthState
import app.rohini.v2.data.auth.Session
import app.rohini.v2.data.auth.SessionManager
import app.rohini.v2.data.auth.SupabaseAuth
import app.rohini.v2.data.auth.jwtSubject
import app.rohini.v2.data.crypto.AesGcmAead
import app.rohini.v2.data.crypto.CryptoException
import app.rohini.v2.data.crypto.SecureCache
import app.rohini.v2.data.local.AnswerDraft
import app.rohini.v2.data.local.CachedResult
import app.rohini.v2.data.local.DraftAnswer
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

class CryptoCacheTest {
    @Test fun aead_roundTrip_and_randomNonce() {
        val a = AesGcmAead(AesGcmAead.randomKey())
        val plain = "Hb 11.2 g/dL".toByteArray()
        val c1 = a.encrypt(plain); val c2 = a.encrypt(plain)
        assertArrayEquals(plain, a.decrypt(c1))
        assertFalse(c1.contentEquals(c2))
        assertFalse(String(c1).contains("Hb"))
    }

    @Test fun aead_tamperedOrWrongKey_fails() {
        val a = AesGcmAead(AesGcmAead.randomKey())
        val c = a.encrypt("secret".toByteArray())
        c[c.size - 1] = (c[c.size - 1].toInt() xor 1).toByte()
        assertThrows(CryptoException::class.java) { a.decrypt(c) }
        assertThrows(CryptoException::class.java) { AesGcmAead(AesGcmAead.randomKey()).decrypt(a.encrypt("x".toByteArray())) }
        assertThrows(CryptoException::class.java) { a.decrypt(ByteArray(5)) }
    }

    @Test fun cache_filesAreEncrypted_namesHashed_clearAll() {
        val dir = Files.createTempDirectory("sc").toFile()
        val c = SecureCache(dir, AesGcmAead(AesGcmAead.randomKey()))
        c.putString("case/abc123/result", "PATIENT TEXT")
        assertEquals("PATIENT TEXT", c.getString("case/abc123/result"))
        val f = dir.listFiles()!!.single()
        assertFalse(f.name.contains("abc123")); assertFalse(f.readText(Charsets.ISO_8859_1).contains("PATIENT"))
        c.clearAll(); assertTrue(c.isEmpty()); assertNull(c.getString("case/abc123/result"))
    }

    @Test fun cache_corruptEntryReadsAsMissing() {
        val dir = Files.createTempDirectory("sc").toFile()
        val c = SecureCache(dir, AesGcmAead(AesGcmAead.randomKey()))
        c.putString("k", "v"); dir.listFiles()!!.single().writeBytes(ByteArray(40))
        assertNull(c.getString("k"))
    }
}

class RepositoryTest {
    @Test fun cases_cachedWhenOffline_butNotOnOtherErrors() = runBlocking<Unit> {
        val e = TestEnv()
        e.api.listCases = { listOf(case("c1", urgent = Urgent(true, "", "r"))) }
        val online = e.repo.cases(); assertFalse(online.fromCache)
        e.api.listCases = { throw fail(ErrorCode.NO_NETWORK) }
        val off = e.repo.cases(); assertTrue(off.fromCache); assertEquals("c1", off.value[0].id)
        assertTrue(e.urgent.isActive("c1"))
        e.api.listCases = { throw fail(ErrorCode.UNAUTHORIZED, 401) }
        assertEquals(ErrorCode.UNAUTHORIZED, runCatching { e.repo.cases() }.exceptionOrNull().let { (it as ApiException).error.code })
    }

    @Test fun offlineWithNothingCached_throwsNoNetwork() = runBlocking<Unit> {
        val e = TestEnv(); e.api.listCases = { throw fail(ErrorCode.NO_NETWORK) }
        val ex = runCatching { e.repo.cases() }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.NO_NETWORK, ex.error.code)
    }

    @Test fun result_cachedAndServedOffline() = runBlocking<Unit> {
        val e = TestEnv()
        e.api.result = { Result(language = "en", sections = listOf(Section("attention", "T", "S"))) }
        val r = e.repo.result("c1"); assertEquals("2026-01-02T03:04:05Z", r.savedAt)
        e.api.result = { throw fail(ErrorCode.TIMEOUT) }
        val off = e.repo.result("c1"); assertTrue(off.fromCache); assertEquals("S", off.value.sections[0].summary)
        e.api.result = { throw fail(ErrorCode.CASE_NOT_READY, 409) }
        assertEquals(ErrorCode.CASE_NOT_READY, (runCatching { e.repo.result("c1") }.exceptionOrNull() as ApiException).error.code)
    }

    @Test fun urgentFromStatusAndChat_reported_usingFixedTextWhenServerMessageBlank() = runBlocking<Unit> {
        val e = TestEnv()
        e.local.saveCase(case("c1", lang = "hi"))
        e.api.status = { Status("reading", urgent = Urgent(true, "", "r1")) }
        e.repo.status("c1")
        assertEquals(e.fixed.get("urgent", "hi"), e.urgent.entries.value["c1"]!!.message)
        e.api.chat = { _, _ -> ChatReply("x", urgent = Urgent(true, "server text", "r2")) }
        e.repo.chat("c2", "hi"); assertEquals("server text", e.urgent.entries.value["c2"]!!.message)
    }

    @Test fun urgentStaysActive_ackPersisted() = runBlocking<Unit> {
        val e = TestEnv()
        e.urgent.report("c1", Urgent(true, "m", "r"), "en")
        e.urgent.report("c1", Urgent(false), "en")
        assertTrue(e.urgent.isActive("c1")); assertFalse(e.urgent.entries.value["c1"]!!.acknowledged)
        e.urgent.acknowledge("c1")
        val again = app.rohini.v2.domain.UrgentTracker(e.local, e.fixed)
        again.report("c1", Urgent(true, "m", "r"), "en")
        assertTrue(again.entries.value["c1"]!!.acknowledged)
    }

    @Test fun deleteCase_removesLocalCopies_evenIfAlready404() = runBlocking<Unit> {
        val e = TestEnv()
        e.api.listCases = { listOf(case("c1")) }; e.repo.cases()
        e.local.saveResult("c1", CachedResult(Result(), "t")); e.local.saveAnswerDraft("c1", AnswerDraft())
        e.urgent.report("c1", Urgent(true, "m", null), "en")
        e.api.deleteCase = { throw fail(ErrorCode.FORBIDDEN_NOT_FOUND, 404) }
        e.repo.deleteCase("c1")
        assertNull(e.local.loadResult("c1")); assertNull(e.local.loadAnswerDraft("c1")); assertNull(e.local.loadCase("c1"))
        assertEquals(0, e.local.loadCases()!!.size); assertFalse(e.urgent.isActive("c1"))
    }

    @Test fun deleteCase_otherError_keepsLocalAndThrows() = runBlocking<Unit> {
        val e = TestEnv(); e.local.saveCase(case("c1"))
        e.api.deleteCase = { throw fail(ErrorCode.NO_NETWORK) }
        assertThrows(ApiException::class.java) { runBlocking { e.repo.deleteCase("c1") } }
        assertNotNull(e.local.loadCase("c1"))
    }

    @Test fun case404_clearsLocalCopy() = runBlocking<Unit> {
        val e = TestEnv(); e.local.saveCase(case("c1")); e.local.saveCases(listOf(case("c1")))
        e.api.getCase = { throw fail(ErrorCode.FORBIDDEN_NOT_FOUND, 404) }
        assertThrows(ApiException::class.java) { runBlocking { e.repo.case("c1") } }
        assertNull(e.local.loadCase("c1")); assertTrue(e.local.loadCases()!!.isEmpty())
    }

    @Test fun factDecision_failedSendKeptAsPending_thenFlushed() = runBlocking<Unit> {
        val e = TestEnv()
        e.api.patchFact = { _, _, _ -> throw fail(ErrorCode.NO_NETWORK) }
        assertThrows(ApiException::class.java) { runBlocking { e.repo.decideFact("c1", "f1", FactPatch("correct", value = "12")) } }
        assertFalse(e.repo.decisions("c1")["f1"]!!.synced)
        assertEquals(1, e.repo.flushPendingDecisions("c1"))
        e.api.patchFact = { _, _, _ -> RecordVersion(5) }
        assertEquals(0, e.repo.flushPendingDecisions("c1"))
        assertTrue(e.repo.decisions("c1")["f1"]!!.synced)
    }

    @Test fun signOut_clearsEverything() = runBlocking<Unit> {
        val e = TestEnv()
        val backend = FakeBackend()
        val s = SessionManager(e.local, backend, { 1000 })
        s.signInWithGoogleIdToken("gid")
        e.local.saveResult("c1", CachedResult(Result(), "t")); e.local.saveChatDraft("c1", "draft")
        s.signOut()
        assertTrue(e.cache.isEmpty()); assertEquals(AuthState.SignedOut, s.state.value)
        assertNull(s.accessToken())
    }
}

class FakeBackend : AuthBackend {
    var refreshCalls = 0
    var user = "u1"
    var refreshError: ApiException? = null
    override suspend fun exchangeGoogleIdToken(idToken: String) = Session("acc-$idToken", "ref1", 1000 + 3600, user)
    override suspend fun refresh(refreshToken: String): Session {
        refreshCalls++; refreshError?.let { throw it }
        return Session("acc-new", "ref2", 1000 + 7200, user)
    }
}

class AuthTest {
    @Test fun session_persistsAndRestores() = runBlocking<Unit> {
        val e = TestEnv(); val m = SessionManager(e.local, FakeBackend(), { 1000 })
        m.signInWithGoogleIdToken("g")
        assertEquals("acc-g", m.accessToken())
        val m2 = SessionManager(e.local, FakeBackend(), { 1000 })
        assertEquals(AuthState.SignedIn("u1"), m2.state.value)
    }

    @Test fun expiredToken_refreshes() = runBlocking<Unit> {
        val e = TestEnv(); val b = FakeBackend(); var now = 1000L
        val m = SessionManager(e.local, b, { now }); m.signInWithGoogleIdToken("g")
        now = 1000 + 3600
        assertEquals("acc-new", m.accessToken()); assertEquals(1, b.refreshCalls)
    }

    @Test fun refreshRejected_returnsNull_networkFailureKeepsOldToken() = runBlocking<Unit> {
        val e = TestEnv(); val b = FakeBackend(); var now = 1000L
        val m = SessionManager(e.local, b, { now }); m.signInWithGoogleIdToken("g")
        now = 5000
        b.refreshError = fail(ErrorCode.NO_NETWORK); assertEquals("acc-g", m.accessToken())
        b.refreshError = fail(ErrorCode.UNAUTHORIZED); assertNull(m.accessToken())
    }

    @Test fun differentAccount_clearsPreviousCache() = runBlocking<Unit> {
        val e = TestEnv(); val b = FakeBackend(); val m = SessionManager(e.local, b, { 1000 })
        m.signInWithGoogleIdToken("g"); e.local.saveChatDraft("c1", "old")
        b.user = "u2"; m.signInWithGoogleIdToken("g2")
        assertEquals("", e.local.loadChatDraft("c1"))
    }

    @Test fun devToken_usesSubFromJwt() = runBlocking<Unit> {
        val e = TestEnv(); val m = SessionManager(e.local, FakeBackend(), { 1000 })
        val payload = java.util.Base64.getUrlEncoder().withoutPadding().encodeToString("""{"sub":"dev-user"}""".toByteArray())
        m.signInWithDevToken("h.$payload.s")
        assertEquals("dev-user", m.userId); assertEquals("dev-user", jwtSubject("h.$payload.s"))
        assertThrows(ApiException::class.java) { runBlocking { m.signInWithDevToken("  ") } }
    }

    @Test fun supabase_idTokenGrant_request() = runBlocking<Unit> {
        val server = MockWebServer().also { it.start() }
        server.enqueue(MockResponse().setBody("""{"access_token":"a","refresh_token":"r","expires_in":100,"user":{"id":"u9"}}"""))
        val auth = SupabaseAuth(server.url("/").toString().trimEnd('/'), "anon-key", OkHttpClient(), { 50 })
        val s = auth.exchangeGoogleIdToken("GID")
        assertEquals("u9", s.userId); assertEquals(150, s.expiresAtS)
        val r = server.takeRequest()
        assertEquals("/auth/v1/token?grant_type=id_token", r.path); assertEquals("anon-key", r.getHeader("apikey"))
        assertEquals("""{"provider":"google","id_token":"GID"}""", r.body.readUtf8())
        server.enqueue(MockResponse().setResponseCode(400).setBody("{}"))
        val ex = runCatching { auth.refresh("rr") }.exceptionOrNull() as ApiException
        assertEquals(ErrorCode.UNAUTHORIZED, ex.error.code)
        assertEquals("/auth/v1/token?grant_type=refresh_token", server.takeRequest().path)
        server.shutdown()
    }
}
