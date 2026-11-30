package app.rohini.v2

import app.rohini.v2.data.api.*
import app.rohini.v2.domain.*
import org.junit.Assert.*
import org.junit.Test
import java.io.File

class SyncTest {
    private val moduleDir = File(System.getProperty("user.dir")) // .../v2/android/app when run by Gradle

    @Test fun bundledFixedTexts_matchSharedSource() {
        val shared = File(moduleDir, "../../shared/fixed_texts.json").readText()
        val bundled = File(moduleDir, "src/main/assets/fixed_texts.json").readText()
        assertEquals("assets/fixed_texts.json is out of sync with v2/shared/fixed_texts.json (copy it)", shared, bundled)
    }

    @Test fun fixedTexts_haveEveryKeyInAllLanguages() {
        val ft = FixedTexts.parse(File(moduleDir, "src/main/assets/fixed_texts.json").readText())
        for (k in listOf("disclaimer", "urgent", "screen_note", "review_running", "incomplete"))
            for (l in listOf("en", "hi", "hinglish")) assertFalse("$k.$l", ft.get(k, l).isNullOrBlank())
        assertNotEquals(ft.get("urgent", "en"), ft.get("urgent", "hi"))
    }

    @Test fun generatedStrings_inSyncWithSharedStringsJson() {
        val script = File(moduleDir, "../tools/gen_strings.py").canonicalPath
        val p = ProcessBuilder("python3", script, "--check").redirectErrorStream(true).start()
        val out = p.inputStream.bufferedReader().readText()
        assertEquals("strings out of sync: $out", 0, p.waitFor())
    }

    @Test fun everyErrorCodeAndStepHasAString() {
        val xml = File(moduleDir, "src/main/res/values/strings.xml").readText()
        for (c in ErrorCode.entries) assertTrue("err_${c.wire}", xml.contains("name=\"err_${c.wire}\""))
        for (s in StepNames.ordered) assertTrue("step_$s", xml.contains("name=\"step_$s\""))
    }
}

class DomainTest {
    @Test fun routing_followsServerState() {
        assertEquals(CaseScreen.UPLOAD, screenFor("created"))
        assertEquals(CaseScreen.PROGRESS, screenFor("reading"))
        assertEquals(CaseScreen.FACTS, screenFor("facts_ready"))
        assertEquals(CaseScreen.QUESTIONS, screenFor("awaiting_answers"))
        assertEquals(CaseScreen.PROGRESS, screenFor("analyzing"))
        assertEquals(CaseScreen.RESULT, screenFor("complete"))
        assertEquals(CaseScreen.RESULT, screenFor("incomplete"))
        assertEquals(CaseScreen.PROGRESS, screenFor("failed"))
    }

    @Test fun sectionViews_contractOrder_hideEmpty_possibilitiesOnlyIfPresent() {
        fun s(id: String, sum: String = "x", items: Int = 0) = Section(id, id, sum, (1..items).map { ResultItem("$id$it", "t") })
        val r = Result(sections = listOf(s("next_steps"), s("changes"), s("attention"), s("conflicts_missing", ""), s("connections", "", 1)))
        assertEquals(listOf("attention", "connections", "changes", "next_steps"), buildSectionViews(r).map { it.id })
        assertFalse(buildSectionViews(r).any { it.id == "possibilities" })
        val withP = r.copy(sections = r.sections + s("possibilities"))
        assertEquals(listOf("attention", "connections", "changes", "possibilities", "next_steps"), buildSectionViews(withP).map { it.id })
    }

    @Test fun sectionViews_nextStepsListUsedWhenNoSection() {
        val v = buildSectionViews(Result(nextSteps = listOf(NextStep("1", "Book a visit"))))
        assertEquals("next_steps", v.single().id); assertEquals("Book a visit", v.single().summary)
        assertTrue(buildSectionViews(Result()).isEmpty())
    }

    @Test fun sourcesAndCopyQuestions() {
        val r = Result(sources = listOf(SourceRef("f1", "d", 1, "e"), SourceRef("f2", "d", 2, "e2")),
            topQuestions = listOf(TopQuestion("a", "Q one"), TopQuestion("b", "Q two")))
        assertEquals(listOf("f1"), sourcesFor(r, ResultItem("i", "t", sourceFactIds = listOf("f1"))).map { it.factId })
        assertEquals("1. Q one\n2. Q two", questionsToCopy(r))
    }

    @Test fun uploadChecks() {
        assertEquals(UploadCheck.Ok, checkUpload("a.pdf", "application/pdf", 1000, 0))
        assertEquals(UploadCheck.Ok, checkUpload("a.JPG", null, 1000, 0))
        assertEquals(UploadCheck.Rejected(ErrorCode.UNSUPPORTED_TYPE), checkUpload("a.docx", "application/msword", 10, 0))
        assertEquals(UploadCheck.Rejected(ErrorCode.FILE_TOO_LARGE), checkUpload("a.png", "image/png", 10L * 1024 * 1024 + 1, 0))
        assertEquals(UploadCheck.Ok, checkUpload("a.png", "image/png", 10L * 1024 * 1024, 14))
        assertEquals(UploadCheck.Rejected(ErrorCode.TOO_MANY_FILES), checkUpload("a.png", "image/png", 10, 15))
    }

    @Test fun languageDefaults() {
        assertEquals(AppLanguage.HI, AppLanguage.defaultFor("hi"))
        assertEquals(AppLanguage.EN, AppLanguage.defaultFor("fr"))
        assertEquals("hi-Latn", AppLanguage.HINGLISH.tag)
        assertEquals(AppLanguage.EN, AppLanguage.fromWire("zz"))
    }
}
