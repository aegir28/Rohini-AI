package app.rohini.v2

import app.rohini.v2.data.api.*
import app.rohini.v2.data.auth.SessionManager
import app.rohini.v2.data.local.DraftAnswer
import app.rohini.v2.data.local.SettingsStore
import app.rohini.v2.data.local.InMemoryPrefs
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.vm.*
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import java.io.ByteArrayInputStream

@OptIn(ExperimentalCoroutinesApi::class)
class UploadViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private fun file(name: String, mime: String = "image/png", size: Long = 100) =
        PickedFile(name, mime, size) { ByteArrayInputStream(ByteArray(size.toInt())) }

    @Test fun clientChecks_rejectOneFile_othersStay() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        vm.add(listOf(file("a.png"), file("b.exe", "application/x-msdownload"), file("c.png", size = 11L * 1024 * 1024)))
        advanceUntilIdle()
        val items = vm.state.value.items
        assertEquals(UploadPhase.OK, items[0].phase)
        assertEquals(ErrorCode.UNSUPPORTED_TYPE, items[1].error)
        assertEquals(ErrorCode.FILE_TOO_LARGE, items[2].error)
        assertEquals(listOf("upload"), e.api.calls.filter { it == "upload" }) // rejected files never hit the server
        assertEquals(1, vm.state.value.usable)
    }

    @Test fun serverRejection_marksRowOnly_andPoorQualityFlagged() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        e.api.upload = { _, f -> if (f.name == "bad.pdf") throw fail(ErrorCode.UNSAFE_FILE, 422) else Document("d1", f.name, f.mime, 1, "read", "poor") }
        vm.add(listOf(file("bad.pdf", "application/pdf"), file("blur.jpg", "image/jpeg")))
        advanceUntilIdle()
        assertEquals(ErrorCode.UNSAFE_FILE, vm.state.value.items[0].error)
        assertTrue(vm.state.value.items[1].poorQuality); assertEquals(UploadPhase.OK, vm.state.value.items[1].phase)
        assertNull(vm.state.value.error) // not a connectivity/auth problem
    }

    @Test fun tooManyFiles_counts15() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        vm.add((1..16).map { file("f$it.png") }); advanceUntilIdle()
        assertEquals(15, vm.state.value.items.count { it.phase == UploadPhase.OK })
        assertEquals(ErrorCode.TOO_MANY_FILES, vm.state.value.items.last().error)
    }

    @Test fun polling_untilRead_orFailed() = runTest(main.dispatcher) {
        val e = TestEnv()
        e.api.upload = { _, f -> Document("d1", f.name, f.mime, 1, "queued") }
        val answers = ArrayDeque(listOf("reading", "read"))
        val src = DocumentStatusSource { _, id -> Document(id, "a.png", "image/png", 1, answers.removeFirst()) }
        val vm = UploadViewModel("c1", e.repo, e.local, e.net, src, pollMs = 1000)
        vm.add(listOf(file("a.png"))); advanceTimeBy(10);
        assertEquals(UploadPhase.CHECKING, vm.state.value.items[0].phase)
        advanceTimeBy(1500); advanceUntilIdle()
        assertEquals(UploadPhase.OK, vm.state.value.items[0].phase)
        assertTrue(answers.isEmpty())
    }

    @Test fun polling_failedStatusShowsReadFailed() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.upload = { _, f -> Document("d1", f.name, f.mime, 1, "queued") }
        val vm = UploadViewModel("c1", e.repo, e.local, e.net, { _, id -> Document(id, "a", "image/png", 1, "failed") }, pollMs = 10)
        vm.add(listOf(file("a.png"))); advanceUntilIdle()
        assertTrue(vm.state.value.items[0].readFailed); assertEquals(UploadPhase.REJECTED, vm.state.value.items[0].phase)
        assertEquals(0, vm.state.value.usable)
    }

    @Test fun start_needsFiles_online_thenAnalyzesWithGoal() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        vm.start(); advanceUntilIdle(); assertFalse(vm.state.value.started)
        vm.add(listOf(file("a.png"))); vm.setGoal("Is my sugar ok?"); advanceUntilIdle()
        var sentGoal: String? = null
        e.api.analyze = { _, g -> sentGoal = g; RunId("r") }
        e.net.flow.value = false; advanceUntilIdle(); vm.start(); advanceUntilIdle()
        assertFalse(vm.state.value.started)
        e.net.flow.value = true; advanceUntilIdle(); vm.start(); advanceUntilIdle()
        assertTrue(vm.state.value.started); assertEquals("Is my sugar ok?", sentGoal)
    }

    @Test fun restart_restoresDocumentsAndGoalDraft() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        vm.add(listOf(file("a.png"))); vm.setGoal("draft"); advanceUntilIdle()
        val vm2 = UploadViewModel("c1", e.repo, e.local, e.net)
        assertEquals("draft", vm2.state.value.goal); assertEquals(1, vm2.state.value.items.size)
        assertEquals("a.png", vm2.state.value.items[0].name)
    }

    @Test fun reopen_restoresFileListFromServer_andPollsUntilRead() = runTest(main.dispatcher) {
        val e = TestEnv() // nothing stored on the phone; the server knows two files
        var polls = 0
        e.api.documents = {
            polls++
            listOf(Document("d1", "a.pdf", "application/pdf", 2, "read"), Document("d2", "b.png", "image/png", 1, if (polls < 3) "reading" else "read", "poor"))
        }
        val vm = UploadViewModel("c1", e.repo, e.local, e.net, pollMs = 1000)
        advanceTimeBy(10)
        assertEquals(listOf("a.pdf", "b.png"), vm.state.value.items.map { it.name })
        assertEquals(UploadPhase.CHECKING, vm.state.value.items[1].phase)
        advanceTimeBy(3000); advanceUntilIdle()
        assertEquals(UploadPhase.OK, vm.state.value.items[1].phase); assertTrue(vm.state.value.items[1].poorQuality)
    }

    @Test fun removeUploadedFile_callsServer() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = UploadViewModel("c1", e.repo, e.local, e.net)
        vm.add(listOf(file("a.png"))); advanceUntilIdle()
        vm.remove(vm.state.value.items[0].key); advanceUntilIdle()
        assertTrue(vm.state.value.items.isEmpty()); assertTrue("deleteDocument" in e.api.calls)
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class ProgressViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private fun st(state: String, el: Int = 1, steps: List<Step> = emptyList()) = Status(state, el, true, steps)

    @Test fun polls_hidesSkipped_stopsAtTerminal() = runTest(main.dispatcher) {
        val e = TestEnv(); val seq = ArrayDeque(listOf(
            st("reading", 3, listOf(Step("reading", "running"), Step("challenge", "skipped"))),
            st("analyzing", 6, listOf(Step("reading", "done"))),
            st("complete", 9),
        ))
        e.api.status = { seq.removeFirst() }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000)
        advanceTimeBy(10)
        assertEquals(listOf("reading"), vm.state.value.steps.map { it.name }); assertNull(vm.state.value.next)
        advanceTimeBy(1000); assertEquals("analyzing", vm.state.value.caseState)
        advanceTimeBy(1000); assertEquals(CaseScreen.RESULT, vm.state.value.next)
        advanceTimeBy(10_000); assertEquals(3, e.api.calls.count { it == "status" }) // stopped
    }

    @Test fun slowLabel_after120s() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.status = { st("analyzing", 130) }
        val vm = ProgressViewModel("c1", e.repo, e.net); advanceTimeBy(10)
        assertTrue(vm.state.value.slow); vm.stopPolling()
    }

    @Test fun networkError_keepsPolling_keepsSteps_thenRecovers() = runTest(main.dispatcher) {
        val e = TestEnv(); var n = 0
        e.api.status = { n++; when (n) { 1 -> st("reading", 1, listOf(Step("reading", "running"))); 2 -> throw fail(ErrorCode.NO_NETWORK); else -> st("reading", 5, listOf(Step("reading", "done"))) } }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000)
        try {
            advanceTimeBy(10)
            advanceTimeBy(1000); assertEquals(ErrorCode.NO_NETWORK, vm.state.value.error?.code); assertEquals(1, vm.state.value.steps.size)
            // after one failure the poll backs off (x2): the next request is 2 s later, not 1 s
            advanceTimeBy(2000); assertNull(vm.state.value.error); assertEquals("done", vm.state.value.steps[0].status)
        } finally { vm.stopPolling() }
    }

    @Test fun notFoundAndUnauthorized_stopPolling() = runTest(main.dispatcher) {
        val e = TestEnv(); var n = 0; e.api.status = { n++; throw fail(ErrorCode.FORBIDDEN_NOT_FOUND, 404) }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000); advanceTimeBy(5000)
        assertTrue(vm.state.value.notFound); assertEquals(1, n)
    }

    @Test fun failed_thenRetry_resumesPolling() = runTest(main.dispatcher) {
        val e = TestEnv(); var failed = true
        e.api.status = { if (failed) st("failed") else st("analyzing", 2) }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000); advanceTimeBy(10)
        assertTrue(vm.state.value.failed)
        failed = false; vm.retry(); advanceTimeBy(10)
        assertTrue("retry" in e.api.calls); assertEquals("analyzing", vm.state.value.caseState)
        vm.stopPolling()
    }

    @Test fun retryDisabledOffline() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.status = { st("failed") }
        val vm = ProgressViewModel("c1", e.repo, e.net, pollMs = 1000); advanceTimeBy(10)
        e.net.flow.value = false; advanceTimeBy(10); vm.retry(); advanceTimeBy(10)
        assertFalse("retry" in e.api.calls)
    }

    @Test fun urgentInStatus_reportedToTracker() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.status = { Status("reading", urgent = Urgent(true, "GO NOW", "r")) }
        val vm = ProgressViewModel("c1", e.repo, e.net); advanceTimeBy(10)
        assertEquals("GO NOW", e.urgent.entries.value["c1"]?.message); vm.stopPolling()
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class FactsViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    @Test fun uncertainFirst_remainingCounter_confirmDecides() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.facts = { listOf(fact("a", "verified"), fact("b"), fact("c")) }
        val vm = FactsViewModel("c1", e.repo); advanceUntilIdle()
        assertEquals(listOf("b", "c"), vm.state.value.uncertain.map { it.fact.id }); assertEquals(2, vm.state.value.remaining)
        vm.confirm("b"); advanceUntilIdle()
        assertEquals(1, vm.state.value.remaining); assertEquals("confirm", vm.state.value.rows.first { it.fact.id == "b" }.decision)
    }

    @Test fun correct_sendsPatch_andShowsCorrectedValueAsUserReported() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.facts = { listOf(fact("b")) }; var sent: FactPatch? = null
        e.api.patchFact = { _, _, p -> sent = p; RecordVersion(2) }
        val vm = FactsViewModel("c1", e.repo); advanceUntilIdle()
        vm.correct("b", "Hb", "12.5", "g/dL", null); advanceUntilIdle()
        assertEquals("correct", sent?.action); assertEquals("12.5", sent?.value)
        val row = vm.state.value.rows[0]; assertEquals("12.5", row.fact.value); assertEquals("user_reported", row.fact.status)
    }

    @Test fun saveFailure_keepsValueAndPending_andRetriesOnReload() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.facts = { listOf(fact("b")) }
        e.api.patchFact = { _, _, _ -> throw fail(ErrorCode.NO_NETWORK) }
        val vm = FactsViewModel("c1", e.repo); advanceUntilIdle()
        vm.correct("b", null, "13", null, null); advanceUntilIdle()
        var row = vm.state.value.rows[0]
        assertEquals("13", row.fact.value); assertTrue(row.pendingSync); assertNotNull(row.error)
        e.api.patchFact = { _, _, _ -> RecordVersion(3) }
        vm.load(); advanceUntilIdle()
        row = vm.state.value.rows[0]; assertFalse(row.pendingSync); assertEquals("13", row.fact.value)
    }

    @Test fun offline_servesCachedFacts() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.facts = { listOf(fact("b")) }
        FactsViewModel("c1", e.repo); advanceUntilIdle()
        e.api.facts = { throw fail(ErrorCode.NO_NETWORK) }
        val vm = FactsViewModel("c1", e.repo); advanceUntilIdle()
        assertTrue(vm.state.value.fromCache); assertEquals(1, vm.state.value.rows.size)
    }

    @Test fun readOnly_doesNotSend() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.facts = { listOf(fact("b")) }
        val vm = FactsViewModel("c1", e.repo, readOnly = true); advanceUntilIdle()
        vm.confirm("b"); advanceUntilIdle(); assertFalse("patchFact" in e.api.calls)
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class QuestionsViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private fun q(id: String, type: String = "single") =
        Question(id, "Text $id", "why $id", type, listOf(Choice("a", "A"), Choice("b", "B")), true)

    @Test fun maxFive_firstIsGoal_walkThroughAndSubmit() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { (1..7).map { q("q$it") } }
        var sent: List<AnswerItem> = emptyList(); e.api.submitAnswers = { _, a -> sent = a }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        assertEquals(5, vm.state.value.questions.size)
        vm.toggleChoice("a", false); vm.next()
        vm.skip(); vm.toggleChoice("a", true); vm.toggleChoice("b", true); vm.next()
        vm.setText("hello"); vm.next()
        assertTrue(vm.state.value.isLast)
        vm.toggleChoice("b", false); vm.submit(); advanceUntilIdle()
        assertTrue(vm.state.value.submitted)
        assertEquals(listOf("q1", "q2", "q3", "q4", "q5"), sent.map { it.questionId })
        assertEquals(listOf("a"), sent[0].choiceIds); assertTrue(sent[1].skipped)
        assertEquals(listOf("a", "b"), sent[2].choiceIds)
        assertEquals("hello", sent[3].text); assertFalse(sent[3].skipped)
        assertEquals(listOf("b"), sent[4].choiceIds)
        assertNull(e.local.loadAnswerDraft("c1")) // draft cleared after success
    }

    @Test fun skipAll_submitsEverythingSkipped() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { listOf(q("q1"), q("q2")) }
        var sent: List<AnswerItem> = emptyList(); e.api.submitAnswers = { _, a -> sent = a }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        vm.skipAll(); advanceUntilIdle()
        assertTrue(sent.all { it.skipped }); assertEquals(2, sent.size); assertTrue(vm.state.value.submitted)
    }

    @Test fun back_goesToPreviousKeepingAnswers() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { listOf(q("q1"), q("q2")) }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        vm.toggleChoice("b", false); vm.next(); vm.back()
        assertEquals(0, vm.state.value.index); assertEquals(listOf("b"), vm.state.value.current.choiceIds)
    }

    @Test fun processRestart_reopensAtFirstUnanswered_skippedStaySkipped() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { listOf(q("q1"), q("q2"), q("q3")) }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        vm.skip(); vm.toggleChoice("a", false); vm.next()
        val vm2 = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        assertEquals(2, vm2.state.value.index)
        assertTrue(vm2.state.value.answers["q1"]!!.skipped); assertEquals(listOf("a"), vm2.state.value.answers["q2"]!!.choiceIds)
    }

    @Test fun submitFailure_keepsAnswers_retryWorks() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { listOf(q("q1")) }
        e.api.submitAnswers = { _, _ -> throw fail(ErrorCode.TIMEOUT) }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        vm.toggleChoice("a", false); vm.submit(); advanceUntilIdle()
        assertEquals(ErrorCode.TIMEOUT, vm.state.value.error?.code); assertFalse(vm.state.value.submitted)
        assertEquals(DraftAnswer(listOf("a")), e.local.loadAnswerDraft("c1")!!.answers["q1"])
        e.api.submitAnswers = { _, _ -> }; vm.submit(); advanceUntilIdle(); assertTrue(vm.state.value.submitted)
    }

    @Test fun noQuestions_flagged() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.questions = { emptyList() }
        val vm = QuestionsViewModel("c1", e.repo, e.local); advanceUntilIdle()
        assertTrue(vm.state.value.none)
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class ResultChatShareViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val full = Result(completeness = "incomplete", sections = listOf(Section("attention", "T", "S")),
        topQuestions = listOf(TopQuestion("t", "Ask this")), urgent = Urgent(true, "URGENT", "r"))

    @Test fun result_ready_reportsUrgent_andIncompleteFlag() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.result = { full }
        val vm = ResultViewModel("c1", e.repo, e.net); advanceUntilIdle()
        assertTrue(vm.state.value.incomplete); assertEquals(1, vm.state.value.sections.size); assertEquals("1. Ask this", vm.state.value.questionsText)
        assertEquals("URGENT", e.urgent.entries.value["c1"]!!.message)
    }

    @Test fun result_notReady_flagged() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.result = { throw fail(ErrorCode.CASE_NOT_READY, 409) }
        val vm = ResultViewModel("c1", e.repo, e.net); advanceUntilIdle()
        assertTrue(vm.state.value.notReady); assertNull(vm.state.value.result)
    }

    @Test fun result_offline_showsCachedCopy_retryDisabled() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.result = { full }
        ResultViewModel("c1", e.repo, e.net); advanceUntilIdle()
        e.api.result = { throw fail(ErrorCode.NO_NETWORK) }; e.net.flow.value = false
        val vm = ResultViewModel("c1", e.repo, e.net); advanceUntilIdle()
        assertTrue(vm.state.value.fromCache); assertEquals("2026-01-02T03:04:05Z", vm.state.value.savedAt)
        vm.retry(); advanceUntilIdle(); assertFalse("retry" in e.api.calls)
    }

    @Test fun result_retryOnline_callsRetry() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.result = { full }
        val vm = ResultViewModel("c1", e.repo, e.net); advanceUntilIdle()
        vm.retry(); advanceUntilIdle(); assertTrue(vm.state.value.retried)
    }

    @Test fun chat_sends_refused_urgent_offlineDisabled_draftKeptOnFailure() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = ChatViewModel("c1", e.repo, e.local, e.net); advanceUntilIdle()
        e.api.chat = { _, _ -> ChatReply("no", refused = true, urgent = Urgent(true, "CHAT URGENT", "r")) }
        vm.setDraft("hello"); vm.send(); advanceUntilIdle()
        assertTrue(vm.state.value.messages.last().refused); assertEquals("", vm.state.value.draft)
        assertEquals("CHAT URGENT", e.urgent.entries.value["c1"]!!.message)
        e.api.chat = { _, _ -> throw fail(ErrorCode.RATE_LIMITED, 429) }
        vm.setDraft("again"); vm.send(); advanceUntilIdle()
        assertEquals("again", vm.state.value.draft); assertEquals(2, vm.state.value.messages.size)
        assertEquals(ErrorCode.RATE_LIMITED, vm.state.value.error?.code)
        e.net.flow.value = false; advanceUntilIdle(); assertFalse(vm.state.value.canSend)
        assertEquals("again", ChatViewModel("c1", e.repo, e.local, e.net).state.value.draft) // restored after restart
    }

    @Test fun share_createAndRevoke_persisted() = runTest(main.dispatcher) {
        val e = TestEnv(); val vm = ShareViewModel("c1", e.repo, e.net); advanceUntilIdle()
        vm.create(); advanceUntilIdle(); assertEquals("tok", vm.state.value.share?.token)
        assertEquals("tok", ShareViewModel("c1", e.repo, e.net).state.value.share?.token)
        vm.revoke(); advanceUntilIdle()
        assertNull(vm.state.value.share); assertNull(e.repo.activeShare("c1"))
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class AppViewModelsTest {
    @get:Rule val main = MainDispatcherRule()

    @Test fun caseList_offlineShowsCache_andRefreshesWhenBackOnline() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.listCases = { listOf(case("c1")) }
        val vm1 = CaseListViewModel(e.repo, e.net) { AppLanguage.EN }; advanceUntilIdle()
        e.api.listCases = { throw fail(ErrorCode.NO_NETWORK) }; e.net.flow.value = false
        val vm = CaseListViewModel(e.repo, e.net) { AppLanguage.EN }; advanceUntilIdle()
        assertTrue(vm.state.value.fromCache); assertEquals(1, vm.state.value.cases.size); assertFalse(vm.state.value.online)
        e.api.listCases = { listOf(case("c1"), case("c2")) }; e.net.flow.value = true; advanceUntilIdle()
        assertFalse(vm.state.value.fromCache); assertEquals(2, vm.state.value.cases.size)
        assertNotNull(vm1)
    }

    @Test fun caseList_newCase_usesAppLanguage_and_delete() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.listCases = { emptyList() }; var lang = ""
        e.api.createCase = { l -> lang = l; case("n1") }
        val vm = CaseListViewModel(e.repo, e.net) { AppLanguage.HINGLISH }; advanceUntilIdle()
        vm.newCase(); advanceUntilIdle()
        assertEquals("hinglish", lang); assertEquals("n1", vm.state.value.openNew)
        vm.delete("n1"); advanceUntilIdle(); assertTrue(vm.state.value.cases.isEmpty())
    }

    @Test fun caseList_deleteFailure_flagged_keepsRow() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.listCases = { listOf(case("c1")) }; e.api.deleteCase = { throw fail(ErrorCode.TIMEOUT) }
        val vm = CaseListViewModel(e.repo, e.net) { AppLanguage.EN }; advanceUntilIdle()
        vm.delete("c1"); advanceUntilIdle()
        assertTrue(vm.state.value.deleteFailed); assertEquals(1, vm.state.value.cases.size)
    }

    @Test fun caseEntry_routesByServerState_savesLocation_urgentReported() = runTest(main.dispatcher) {
        val e = TestEnv()
        e.api.getCase = { case(it, "awaiting_answers", Urgent(true, "U", "r")) }
        val vm = CaseEntryViewModel("c1", e.repo, e.local); advanceUntilIdle()
        assertEquals(CaseScreen.QUESTIONS, vm.state.value.screen)
        assertEquals("c1", e.local.loadLocation()?.caseId); assertTrue(e.urgent.isActive("c1"))
    }

    @Test fun caseEntry_notFound_and_offlineCache() = runTest(main.dispatcher) {
        val e = TestEnv(); e.api.getCase = { case(it, "complete") }
        CaseEntryViewModel("c1", e.repo, e.local); advanceUntilIdle()
        e.api.getCase = { throw fail(ErrorCode.NO_NETWORK) }
        assertEquals(CaseScreen.RESULT, CaseEntryViewModel("c1", e.repo, e.local).also { advanceUntilIdle() }.state.value.screen)
        e.api.getCase = { throw fail(ErrorCode.FORBIDDEN_NOT_FOUND, 404) }
        val vm = CaseEntryViewModel("c1", e.repo, e.local); advanceUntilIdle()
        assertTrue(vm.state.value.notFound)
    }

    @Test fun signIn_success_and_failure() = runTest(main.dispatcher) {
        val e = TestEnv(); val session = SessionManager(e.local, FakeBackend(), { 1000 })
        val bad = SignInViewModel(session) { throw fail(ErrorCode.UNKNOWN) }
        bad.signInWithGoogle(); advanceUntilIdle(); assertNotNull(bad.state.value.error); assertFalse(bad.state.value.done)
        val good = SignInViewModel(session) { "gid" }
        good.signInWithGoogle(); advanceUntilIdle(); assertTrue(good.state.value.done)
        assertEquals("u1", session.userId)
    }

    @Test fun settings_language_secure_signOut() = runTest(main.dispatcher) {
        val e = TestEnv(); val store = SettingsStore(InMemoryPrefs()); val session = SessionManager(e.local, FakeBackend(), { 1000 })
        session.signInWithGoogleIdToken("g"); e.local.saveChatDraft("c1", "x")
        var applied: AppLanguage? = null
        val vm = SettingsViewModel(store, session, { "hi" }) { applied = it }
        assertEquals(AppLanguage.HI, vm.state.value.language) // default from phone
        vm.setLanguage(AppLanguage.HINGLISH); assertEquals(AppLanguage.HINGLISH, applied); assertEquals(AppLanguage.HINGLISH, store.language)
        vm.setFlagSecure(true); assertTrue(store.flagSecure)
        vm.signOut(); advanceUntilIdle()
        assertTrue(vm.state.value.signedOut); assertTrue(e.cache.isEmpty())
        assertEquals(AppLanguage.HINGLISH, store.language) // language is kept
    }

    @Test fun consent_requiresTick_rememberedPerAccount() = runTest(main.dispatcher) {
        val store = SettingsStore(InMemoryPrefs()); val vm = ConsentViewModel(store) { "u1" }
        vm.accept(); assertFalse(store.consentAccepted("u1"))
        vm.setChecked(true); vm.accept(); assertTrue(store.consentAccepted("u1")); assertFalse(store.consentAccepted("u2"))
    }
}
