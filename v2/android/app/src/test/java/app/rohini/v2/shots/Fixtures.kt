package app.rohini.v2.shots

import app.rohini.v2.data.api.Case
import app.rohini.v2.data.api.Choice
import app.rohini.v2.data.api.Document
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.FactSource
import app.rohini.v2.data.api.Question
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.ResultItem
import app.rohini.v2.data.api.Section
import app.rohini.v2.data.api.ShareInfo
import app.rohini.v2.data.api.SourceRef
import app.rohini.v2.data.api.Step
import app.rohini.v2.data.api.TopQuestion
import app.rohini.v2.data.api.Urgent
import app.rohini.v2.domain.buildSectionViews
import app.rohini.v2.data.local.DraftAnswer
import app.rohini.v2.vm.CaseListUiState
import app.rohini.v2.vm.ChatMessage
import app.rohini.v2.vm.ChatUiState
import app.rohini.v2.vm.FactRow
import app.rohini.v2.vm.FactsUiState
import app.rohini.v2.vm.ProgressUiState
import app.rohini.v2.vm.QuestionsUiState
import app.rohini.v2.vm.ResultUiState
import app.rohini.v2.vm.ShareUiState
import app.rohini.v2.vm.UploadItem
import app.rohini.v2.vm.UploadPhase
import app.rohini.v2.vm.UploadUiState
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.io.File

/** Synthetic fixtures only (made-up lab values, made-up text). Fixed texts come from the bundled fixed_texts.json. */
enum class Lang(val tag: String, val key: String) { EN("en", "en"), HI("b+hi+Deva", "hi"), HINGLISH("b+hi+Latn", "hinglish") }

private val fixed: JsonObject by lazy {
    val f = listOf("src/main/assets/fixed_texts.json", "app/src/main/assets/fixed_texts.json").map(::File).first { it.exists() }
    Json.parseToJsonElement(f.readText()).jsonObject
}

fun fixedText(name: String, l: Lang): String = fixed[name]!!.jsonObject[l.key]!!.jsonPrimitive.content

private fun pick(l: Lang, en: String, hi: String, hing: String) = when (l) { Lang.EN -> en; Lang.HI -> hi; Lang.HINGLISH -> hing }

object Fx {
    fun cases(l: Lang, urgentOne: Boolean = true) = listOf(
        Case("c3", l.key, "analyzing", 3, 3, "2026-11-28T09:30:00Z"),
        Case("c2", l.key, "complete", 5, 2, "2026-11-20T15:05:00Z", if (urgentOne) Urgent(true, fixedText("urgent", l), "rule_x") else null),
        Case("c1", l.key, "facts_ready", 2, 1, "2026-11-10T11:00:00Z"),
        Case("c0", l.key, "incomplete", 4, 4, "2026-11-02T08:20:00Z"),
    )

    fun casesFilled(l: Lang) = CaseListUiState(loading = false, cases = cases(l))

    fun upload(l: Lang) = UploadUiState(
        items = listOf(
            UploadItem("a", "lab_report_march.pdf", UploadPhase.OK, Document("d1", "lab_report_march.pdf", "application/pdf", 2, "read", "good")),
            UploadItem("b", "prescription_photo.jpg", UploadPhase.OK, Document("d2", "prescription_photo.jpg", "image/jpeg", 1, "read", "poor")),
            UploadItem("c", "scan_wide.png", UploadPhase.UPLOADING),
            UploadItem("d", "notes.docx", UploadPhase.REJECTED, error = app.rohini.v2.data.api.ErrorCode.UNSUPPORTED_TYPE),
        ),
        goal = pick(l, "Should I worry about my sugar report?", "क्या मुझे अपनी शुगर रिपोर्ट की चिंता करनी चाहिए?", "Kya mujhe apni sugar report ki chinta karni chahiye?"),
    )

    private val stepNames = listOf("upload_check", "reading", "case_building", "questions", "interim_review", "domain_screen", "deep_review", "challenge", "verify", "ledger", "compose", "final_checks")

    fun steps(done: Int, running: Boolean = true) = stepNames.mapIndexed { i, n ->
        Step(n, when { i < done -> "done"; i == done && running -> "running"; else -> "pending" })
    }

    fun progressReading() = ProgressUiState(loaded = true, caseState = "reading", elapsedS = 48, steps = steps(2), reviewRunning = false)
    fun progressAnalyzing() = ProgressUiState(loaded = true, caseState = "analyzing", elapsedS = 140, steps = steps(7), reviewRunning = true)

    fun facts(l: Lang): FactsUiState {
        val src = FactSource("d1", 1, "HbA1c 7.9 %")
        val rows = listOf(
            FactRow(Fact("f1", "lab", "HbA1c", "7.9", "%", "4.0 - 5.6", "2026-03-12", "uncertain", 0.6, src), null, false),
            FactRow(Fact("f2", "lab", "Fasting glucose", "152", "mg/dL", "70 - 99", "2026-03-12", "uncertain", 0.55, FactSource("d1", 2, "Glucose (F) 152")), null, false),
            FactRow(Fact("f3", "lab", "Creatinine", "1.1", "mg/dL", "0.6 - 1.3", "2026-03-12", "verified", 0.97, FactSource("d1", 1, "Creatinine 1.1")), "confirm", false),
            FactRow(Fact("f4", "medicine", "Metformin 500 mg", pick(l, "twice a day", "दिन में दो बार", "din mein do baar"), null, null, null, "user_reported"), "confirm", false),
        )
        return FactsUiState(loading = false, rows = rows)
    }

    fun questions(l: Lang, index: Int = 0): QuestionsUiState {
        val qs = listOf(
            Question("q1", pick(l, "What do you want us to help you understand or decide?", "आप क्या समझना या तय करना चाहते हैं?", "Aap kya samajhna ya tay karna chahte hain?"),
                pick(l, "This keeps the review focused on what matters to you.", "इससे समीक्षा आपके काम की बातों पर रहती है।", "Isse review aapke kaam ki baaton par rehta hai."), "text"),
            Question("q2", pick(l, "How long have you had these symptoms?", "ये लक्षण कब से हैं?", "Yeh symptoms kab se hain?"),
                pick(l, "The time period helps put the numbers in context.", "समय से संख्याओं का मतलब समझने में मदद मिलती है।", "Time se numbers ka matlab samajhne mein madad milti hai."), "single",
                listOf(Choice("a", pick(l, "Less than a week", "एक हफ़्ते से कम", "Ek hafte se kam")), Choice("b", pick(l, "A few weeks", "कुछ हफ़्ते", "Kuch hafte")), Choice("c", pick(l, "Months", "कई महीने", "Kai mahine")))),
        )
        return QuestionsUiState(loading = false, questions = qs, index = index, current = if (index == 1) DraftAnswer(choiceIds = listOf("b")) else DraftAnswer(text = ""))
    }

    fun result(l: Lang, incomplete: Boolean = false): Result {
        val sources = listOf(SourceRef("f1", "d1", 1, "HbA1c 7.9 %"), SourceRef("f2", "d1", 2, "Glucose (F) 152"))
        return Result(
            caseVersion = 4, language = l.key, completeness = if (incomplete) "incomplete" else "complete",
            disclaimer = fixedText("disclaimer", l), screenNote = fixedText("screen_note", l),
            sections = listOf(
                Section("attention", "", pick(l, "Your report shows two sugar readings that are higher than the usual range written next to them.", "आपकी रिपोर्ट में शुगर की दो रीडिंग उनके साथ लिखी सामान्य सीमा से ज़्यादा दिखती हैं।", "Aapki report mein sugar ki do reading unke saath likhi usual range se zyada dikhti hain."),
                    listOf(ResultItem("i1", pick(l, "HbA1c is 7.9 %; the range on the report is 4.0 - 5.6 %.", "HbA1c 7.9 % है; रिपोर्ट में सीमा 4.0 - 5.6 % लिखी है।", "HbA1c 7.9 % hai; report mein range 4.0 - 5.6 % likhi hai."), pick(l, "Written on page 1 of your lab report.", "आपकी लैब रिपोर्ट के पेज 1 पर लिखा है।", "Aapki lab report ke page 1 par likha hai."), listOf("f1")))),
                Section("connections", "", pick(l, "The fasting glucose on page 2 points the same way as the HbA1c.", "पेज 2 पर फास्टिंग ग्लूकोज़ भी HbA1c जैसी ही दिशा में है।", "Page 2 par fasting glucose bhi HbA1c jaisi hi disha mein hai."),
                    listOf(ResultItem("i2", pick(l, "Fasting glucose is 152 mg/dL.", "फास्टिंग ग्लूकोज़ 152 mg/dL है।", "Fasting glucose 152 mg/dL hai."), null, listOf("f2")))),
                Section("changes", "", pick(l, "No earlier report was added, so we cannot show what has changed.", "पहले की कोई रिपोर्ट नहीं जोड़ी गई, इसलिए बदलाव नहीं दिखा सकते।", "Pehle ki koi report nahi judi, isliye badlav nahi dikha sakte."), emptyList()),
                Section("conflicts_missing", "", pick(l, "The medicine list does not say the dose time, and no kidney test date is written.", "दवा की सूची में खुराक का समय नहीं लिखा और किडनी जाँच की तारीख़ नहीं है।", "Dawai ki list mein dose ka time nahi likha aur kidney test ki date nahi hai."), emptyList()),
                Section("next_steps", "", pick(l, "Take your papers to your doctor and ask the questions below.", "अपने कागज़ात डॉक्टर के पास ले जाएँ और नीचे के सवाल पूछें।", "Apne papers doctor ke paas le jayein aur neeche ke sawaal poochein."), emptyList()),
            ),
            topQuestions = listOf(
                TopQuestion("t1", pick(l, "Are my sugar readings something to act on now?", "क्या मेरी शुगर रीडिंग पर अभी कुछ करना चाहिए?", "Kya meri sugar reading par abhi kuch karna chahiye?"),
                    pick(l, "Two readings are above the printed range.", "दो रीडिंग छपी सीमा से ऊपर हैं।", "Do reading chhapi range se upar hain."), listOf("f1", "f2"), "urgency"),
                TopQuestion("t2", pick(l, "Which tests should be repeated, and when?", "कौन सी जाँचें कब दोबारा करानी चाहिए?", "Kaun si jaanch kab dobara karani chahiye?"),
                    pick(l, "No earlier report was available to compare.", "तुलना के लिए पहले की रिपोर्ट नहीं थी।", "Tulna ke liye pehle ki report nahi thi."), listOf("f1"), "tests"),
            ),
            sources = sources,
        )
    }

    fun resultState(l: Lang, incomplete: Boolean = false, cached: Boolean = false, online: Boolean = true): ResultUiState {
        val r = result(l, incomplete)
        return ResultUiState(loading = false, result = r, sections = buildSectionViews(r), fromCache = cached, savedAt = if (cached) "2026-11-29T18:00:00Z" else null, online = online)
    }

    fun chat(l: Lang) = ChatUiState(
        messages = listOf(
            ChatMessage(true, pick(l, "What does HbA1c mean in my report?", "मेरी रिपोर्ट में HbA1c का क्या मतलब है?", "Meri report mein HbA1c ka kya matlab hai?")),
            ChatMessage(false, pick(l, "Your report lists HbA1c as 7.9 % on page 1, next to a printed range of 4.0 - 5.6 %. Your doctor can explain what that means for you.", "आपकी रिपोर्ट के पेज 1 पर HbA1c 7.9 % लिखा है और साथ में छपी सीमा 4.0 - 5.6 % है। इसका आपके लिए क्या मतलब है, यह डॉक्टर समझा सकते हैं।", "Aapki report ke page 1 par HbA1c 7.9 % likha hai aur saath mein chhapi range 4.0 - 5.6 % hai. Iska aapke liye kya matlab hai, doctor samjha sakte hain."), sourceFactIds = listOf("f1")),
            ChatMessage(true, pick(l, "Should I stop my medicine?", "क्या मुझे अपनी दवा बंद कर देनी चाहिए?", "Kya mujhe apni dawai band kar deni chahiye?")),
            ChatMessage(false, pick(l, "We cannot help with changing medicines. Please ask your doctor.", "दवा बदलने के बारे में हम मदद नहीं कर सकते। कृपया अपने डॉक्टर से पूछें।", "Dawai badalne ke baare mein hum madad nahi kar sakte. Kripya apne doctor se poochein."), refused = true),
        ),
        draft = "",
    )

    fun share() = ShareUiState(share = ShareInfo("tok", "https://example.invalid/s/Xy12AbCd34", "2026-12-01T09:30:00Z"))
}
