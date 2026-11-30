package app.rohini.v2.shots

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import app.cash.paparazzi.DeviceConfig
import app.cash.paparazzi.Paparazzi
import com.android.ide.common.rendering.api.SessionParams
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.ui.CaseEntryContent
import app.rohini.v2.ui.CaseListContent
import app.rohini.v2.ui.ChatContent
import app.rohini.v2.ui.ConsentContent
import app.rohini.v2.ui.FactsContent
import app.rohini.v2.ui.ProgressContent
import app.rohini.v2.ui.QuestionsContent
import app.rohini.v2.ui.ResultContent
import app.rohini.v2.ui.SettingsContent
import app.rohini.v2.ui.ShareContent
import app.rohini.v2.ui.SignInContent
import app.rohini.v2.ui.SourcesSheetContent
import app.rohini.v2.ui.UploadContent
import app.rohini.v2.ui.UrgentContent
import app.rohini.v2.ui.components.UrgentBanner
import app.rohini.v2.ui.theme.RohiniTheme
import app.rohini.v2.vm.CaseEntryUiState
import app.rohini.v2.vm.CaseListUiState
import app.rohini.v2.vm.ChatUiState
import app.rohini.v2.vm.ConsentUiState
import app.rohini.v2.vm.SettingsUiState
import app.rohini.v2.vm.ShareUiState
import app.rohini.v2.vm.SignInUiState
import app.rohini.v2.vm.UploadUiState
import app.rohini.v2.data.api.SourceRef
import com.android.resources.NightMode
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

/**
 * JVM screenshot tests (Paparazzi / layoutlib, no emulator). Each variant renders every key screen and state with
 * synthetic data. Variants: language (en, hi, hinglish) x font scale (1.0, 2.0) x theme (light, dark).
 * Images are written by `./gradlew recordPaparazziDebug` to app/src/test/snapshots/images (git-ignored) and by plain
 * `testDebugUnitTest` to app/build/reports/paparazzi.
 */
@RunWith(Parameterized::class)
class ScreenShotTest(private val v: Variant) {
    data class Variant(val lang: Lang, val fontScale: Float, val dark: Boolean) {
        val id get() = "${lang.key}-${if (fontScale == 1f) "x1" else "x2"}-${if (dark) "dark" else "light"}"
        override fun toString() = id
    }

    companion object {
        @JvmStatic @Parameterized.Parameters(name = "{0}")
        fun variants(): List<Variant> = buildList {
            for (l in Lang.entries) for (fs in listOf(1f, 2f)) for (d in listOf(false, true)) add(Variant(l, fs, d))
        }
    }

    @get:Rule val paparazzi = Paparazzi(
        deviceConfig = DeviceConfig.PIXEL_5.copy(
            locale = v.lang.tag, fontScale = v.fontScale, nightMode = if (v.dark) NightMode.NIGHT else NightMode.NOTNIGHT,
        ),
        theme = "android:Theme.Material.Light.NoActionBar",
        renderingMode = SessionParams.RenderingMode.NORMAL,
        showSystemUi = false,
    )

    private fun shot(name: String, content: @Composable () -> Unit) {
        paparazzi.snapshot(name = "${v.id}_$name") {
            RohiniTheme(darkTheme = v.dark) {
                Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) { content() }
            }
        }
    }

    private val lang get() = v.lang
    private val docs = mapOf("d1" to "lab_report_march.pdf", "d2" to "prescription_photo.jpg")
    private val appLang get() = when (lang) { Lang.EN -> AppLanguage.EN; Lang.HI -> AppLanguage.HI; Lang.HINGLISH -> AppLanguage.HINGLISH }
    private val n = {}

    @Test fun entryAndSettings() {
        shot("01_signin") { SignInContent(SignInUiState(), appLang, {}, {}) }
        shot("02_consent") { ConsentContent(ConsentUiState(checked = false), {}, {}) }
        shot("02b_consent_checked") { ConsentContent(ConsentUiState(checked = true), {}, {}) }
        shot("03_cases_empty") { CaseListContent(CaseListUiState(loading = false), {}, n, n, n, {}) }
        shot("04_cases_filled") { CaseListContent(Fx.casesFilled(lang), {}, n, n, n, {}) }
        shot("05_cases_offline") { CaseListContent(CaseListUiState(loading = false, cases = Fx.cases(lang, false), online = false, fromCache = true), {}, n, n, n, {}) }
        shot("05b_cases_error") { CaseListContent(CaseListUiState(loading = false, error = AppError(ErrorCode.NO_NETWORK)), {}, n, n, n, {}) }
        shot("06_settings") { SettingsContent(SettingsUiState(appLang, flagSecure = true), n, {}, {}, n, n, n) }
        shot("07_entry_loading") { CaseEntryContent(CaseEntryUiState(), n, n) }
    }

    @Test fun uploadAndProgress() {
        shot("10_upload_empty") { UploadContent(UploadUiState(), n, n, n, n, n, {}, n, {}, {}) }
        shot("11_upload_files") { UploadContent(Fx.upload(lang), n, n, n, n, n, {}, n, {}, {}) }
        shot("12_reading_progress") { ProgressContent(Fx.progressReading(), {}, n, n, n, n) }
        shot("13_analyzing_early") { ProgressContent(Fx.progressAnalyzing().copy(caseState = "analyzing"), {}, n, n, n, n) }
        shot("13b_progress_failed") { ProgressContent(Fx.progressReading().copy(caseState = "failed"), {}, n, n, n, n) }
    }

    @Test fun factsAndQuestions() {
        shot("20_check_facts") { FactsContent(Fx.facts(lang), false, docs, n, n, n, {}, {}, {}) }
        shot("21_facts_early_readonly") { FactsContent(Fx.facts(lang), true, docs, n, n, n, {}, {}, {}) }
        shot("22_question_goal") { QuestionsContent(Fx.questions(lang, 0), n, n, n, n, { _, _ -> }, {}, n, n) }
        shot("23_question_choice") { QuestionsContent(Fx.questions(lang, 1), n, n, n, n, { _, _ -> }, {}, n, n) }
    }

    @Test fun result() {
        shot("30_result_simple") { ResultContent(Fx.resultState(lang), docs, false, n, n, n, {}, n, n, n, n) }
        shot("31_result_details") { ResultContent(Fx.resultState(lang), docs, false, n, n, n, {}, n, n, n, n, initiallyExpanded = true) }
        shot("32_result_incomplete") { ResultContent(Fx.resultState(lang, incomplete = true), docs, false, n, n, n, {}, n, n, n, n) }
        shot("33_result_offline_cached") { ResultContent(Fx.resultState(lang, cached = true, online = false), docs, false, n, n, n, {}, n, n, n, n) }
        shot("34_sources_sheet") { SourcesSheetContent(listOf(SourceRef("f1", "d1", 1, "HbA1c 7.9 %")), docs) {} }
        shot("35_urgent_banner_on_result") {
            Column { UrgentBanner {}; Box(Modifier.weight(1f)) { ResultContent(Fx.resultState(lang), docs, false, n, n, n, {}, n, n, n, n) } }
        }
    }

    @Test fun urgentChatShare() {
        shot("40_urgent_overlay") { UrgentContent(fixedText("urgent", lang), n, n, n) }
        shot("41_chat") { ChatContent(Fx.chat(lang), n, {}, n) }
        shot("41b_chat_offline") { ChatContent(ChatUiState(online = false), n, {}, n) }
        shot("42_share_start") { ShareContent(ShareUiState(), false, n, n, {}, {}, n) }
        shot("43_share_active") { ShareContent(Fx.share(), false, n, n, {}, {}, n) }
    }
}
