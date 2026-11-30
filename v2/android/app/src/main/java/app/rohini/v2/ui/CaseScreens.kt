package app.rohini.v2.ui

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.rohini.v2.R
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.Question
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.domain.Limits
import app.rohini.v2.platform.pickedFileFrom
import app.rohini.v2.ui.components.AppScaffold
import app.rohini.v2.ui.components.ChipKind
import app.rohini.v2.ui.components.ChoiceRow
import app.rohini.v2.ui.components.EmptyState
import app.rohini.v2.ui.components.ErrorBlock
import app.rohini.v2.ui.components.FactCard
import app.rohini.v2.ui.components.Loading
import app.rohini.v2.ui.components.NoticeBanner
import app.rohini.v2.ui.components.NoticeKind
import app.rohini.v2.ui.components.PrimaryButton
import app.rohini.v2.ui.components.QuestionHeader
import app.rohini.v2.ui.components.RCard
import app.rohini.v2.ui.components.ReviewRunningBanner
import app.rohini.v2.ui.components.SecondaryButton
import app.rohini.v2.ui.components.SectionHeader
import app.rohini.v2.ui.components.StatusChip
import app.rohini.v2.ui.components.StepRow
import app.rohini.v2.ui.components.TextAction
import app.rohini.v2.ui.components.isLargeText
import app.rohini.v2.ui.components.errorTextFor
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing
import app.rohini.v2.vm.CaseEntryUiState
import app.rohini.v2.vm.CaseEntryViewModel
import app.rohini.v2.vm.FactsUiState
import app.rohini.v2.vm.FactsViewModel
import app.rohini.v2.vm.ProgressUiState
import app.rohini.v2.vm.ProgressViewModel
import app.rohini.v2.vm.QuestionsUiState
import app.rohini.v2.vm.QuestionsViewModel
import app.rohini.v2.vm.UploadItem
import app.rohini.v2.vm.UploadPhase
import app.rohini.v2.vm.UploadUiState
import app.rohini.v2.vm.UploadViewModel
import java.io.File

// ---------------------------------------------------------------- case entry (decides the screen from server state)

@Composable
fun CaseEntryScreen(vm: CaseEntryViewModel, onRoute: (CaseScreen) -> Unit, onBackToList: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.screen) { s.screen?.let(onRoute) }
    CaseEntryContent(s, onRetry = vm::load, onBackToList = onBackToList)
}

@Composable
fun CaseEntryContent(s: CaseEntryUiState, onRetry: () -> Unit, onBackToList: () -> Unit) {
    AppScaffold(stringResource(R.string.app_name), onBack = onBackToList) {
        val err = s.error
        if (err == null) Loading() else {
            ErrorBlock(err, if (s.notFound) null else onRetry)
            SecondaryButton(stringResource(R.string.btn_back), onBackToList)
        }
    }
}

// ---------------------------------------------------------------- upload

@Composable
fun UploadScreen(vm: UploadViewModel, onStarted: () -> Unit, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    LaunchedEffect(s.started) { if (s.started) onStarted() }

    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(Limits.MAX_FILES)) { uris ->
        vm.add(uris.mapNotNull { pickedFileFrom(ctx.contentResolver, it) })
    }
    val pdf = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        vm.add(uris.mapNotNull { pickedFileFrom(ctx.contentResolver, it) })
    }
    var pendingPhoto by rememberSaveable { mutableStateOf<String?>(null) }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val path = pendingPhoto; pendingPhoto = null
        if (path != null) {
            val file = File(path)
            val picked = if (ok) pickedFileFrom(ctx.contentResolver, FileProvider.getUriForFile(ctx, "${ctx.packageName}.captures", file)) else null
            // the plaintext photo is deleted as soon as the upload attempt (or the client check) is over
            if (picked == null) file.delete() else vm.add(listOf(picked.withCleanup { file.delete() }))
        }
    }
    var cameraRationale by rememberSaveable { mutableStateOf(false) }
    var cameraAccepted by rememberSaveable { mutableStateOf(false) }
    fun launchCamera() {
        val dir = app.rohini.v2.platform.Captures.dir(ctx)
        val f = File(dir, "photo-${System.currentTimeMillis()}.jpg")
        pendingPhoto = f.absolutePath
        camera.launch(FileProvider.getUriForFile(ctx, "${ctx.packageName}.captures", f))
    }
    var removing by remember { mutableStateOf<UploadItem?>(null) }

    UploadContent(
        s, onBack = onBack,
        onCamera = { if (cameraAccepted) launchCamera() else cameraRationale = true },
        onGallery = { gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
        onPdf = { pdf.launch(arrayOf("application/pdf")) },
        onStart = vm::start, onGoal = vm::setGoal, onDismissError = vm::dismissError,
        onRemove = { item -> if (item.doc != null) removing = item else vm.remove(item.key) },
        onRetake = { item -> vm.remove(item.key); cameraRationale = !cameraAccepted; if (cameraAccepted) launchCamera() },
    )
    if (cameraRationale) {
        AlertDialog(
            onDismissRequest = { cameraRationale = false },
            title = { Text(stringResource(R.string.perm_camera_title)) },
            text = { Text(stringResource(R.string.perm_camera_rationale)) },
            confirmButton = { TextButton(onClick = { cameraRationale = false; cameraAccepted = true; launchCamera() }) { Text(stringResource(R.string.perm_allow)) } },
            dismissButton = { TextButton(onClick = { cameraRationale = false }) { Text(stringResource(R.string.perm_not_now)) } },
        )
    }
    removing?.let { item ->
        AlertDialog(
            onDismissRequest = { removing = null },
            text = { Text(stringResource(R.string.upload_remove_confirm)) },
            confirmButton = { TextButton(onClick = { removing = null }) { Text(stringResource(R.string.btn_cancel)) } },
            dismissButton = { TextButton(onClick = { vm.remove(item.key); removing = null }) { Text(stringResource(R.string.upload_remove), color = Rohini.colors.danger) } },
        )
    }
}

@Composable
fun UploadContent(
    s: UploadUiState, onBack: () -> Unit, onCamera: () -> Unit, onGallery: () -> Unit, onPdf: () -> Unit,
    onStart: () -> Unit, onGoal: (String) -> Unit, onDismissError: () -> Unit,
    onRemove: (UploadItem) -> Unit, onRetake: (UploadItem) -> Unit,
) {
    AppScaffold(
        stringResource(R.string.upload_title), onBack = onBack, offline = !s.online,
        bottomBar = { PrimaryButton(stringResource(R.string.upload_start), onStart, enabled = s.canStart, loading = s.starting) },
    ) {
        Text(stringResource(R.string.upload_hint, Limits.MAX_FILES, (Limits.MAX_FILE_BYTES / (1024 * 1024)).toInt()))
        Text(stringResource(R.string.upload_tip_photo), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        val cam = stringResource(R.string.a11y_camera_button); val gal = stringResource(R.string.a11y_gallery_button); val pd = stringResource(R.string.a11y_pdf_button)
        // three equal buttons
        SecondaryButton(stringResource(R.string.upload_camera), onCamera, enabled = s.online, modifier = Modifier.semantics { contentDescription = cam })
        SecondaryButton(stringResource(R.string.upload_gallery), onGallery, enabled = s.online, modifier = Modifier.semantics { contentDescription = gal })
        SecondaryButton(stringResource(R.string.upload_pdf), onPdf, enabled = s.online, modifier = Modifier.semantics { contentDescription = pd })
        s.error?.let { ErrorBlock(it, onDismissError, retryLabel = stringResource(R.string.btn_ok)) }
        if (s.items.isEmpty()) EmptyState(stringResource(R.string.upload_empty_hint))
        s.items.forEach { item -> UploadRow(item, onRemove = { onRemove(item) }, onRetake = { onRetake(item) }) }
        OutlinedTextField(
            value = s.goal, onValueChange = onGoal, modifier = Modifier.fillMaxWidth(), minLines = 2,
            label = { Text(stringResource(R.string.upload_goal_label)) },
            placeholder = { Text(stringResource(R.string.upload_goal_hint)) },
        )
        Text(stringResource(R.string.progress_body), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun UploadRow(item: UploadItem, onRemove: () -> Unit, onRetake: () -> Unit) {
    RCard {
        val (status, kind) = when (item.phase) {
            UploadPhase.UPLOADING -> stringResource(R.string.upload_uploading, item.name) to ChipKind.Progress
            UploadPhase.CHECKING -> stringResource(R.string.upload_checking, item.name) to ChipKind.Progress
            UploadPhase.OK -> stringResource(R.string.upload_ok, item.name) to ChipKind.Checked
            UploadPhase.REJECTED -> item.name to ChipKind.Failed
        }
        StatusChip(status, kind, Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        if (item.phase == UploadPhase.REJECTED) {
            NoticeBanner(
                NoticeKind.Caution,
                (if (item.readFailed) stringResource(R.string.doc_status_failed) else errorTextFor(item.error ?: ErrorCode.UNKNOWN)) +
                    if (item.error != ErrorCode.NOT_SYNTHETIC) "\n" + stringResource(R.string.upload_rejected_other) else "",
                title = stringResource(R.string.upload_rejected_title),
            )
        }
        if (item.poorQuality) {
            NoticeBanner(NoticeKind.Caution, stringResource(R.string.upload_poor_quality))
            SecondaryButton(stringResource(R.string.upload_retake), onRetake)
        }
        val rm = stringResource(R.string.a11y_remove_file, item.name)
        TextAction(stringResource(R.string.upload_remove), onRemove, Modifier.semantics { contentDescription = rm }, destructive = true)
    }
}

// ---------------------------------------------------------------- progress

@Composable
fun ProgressScreen(vm: ProgressViewModel, onNext: (CaseScreen) -> Unit, onSeeEarly: () -> Unit, onBack: () -> Unit, onUnauthorized: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.unauthorized) { if (s.unauthorized) onUnauthorized() }
    ProgressContent(s, onNext, onSeeEarly, onBack, onRetry = vm::retry, onRefresh = vm::refreshNow)
}

@Composable
fun ProgressContent(s: ProgressUiState, onNext: (CaseScreen) -> Unit, onSeeEarly: () -> Unit, onBack: () -> Unit, onRetry: () -> Unit, onRefresh: () -> Unit) {
    val analyzing = s.caseState == "analyzing"
    val large = isLargeText()
    AppScaffold(
        stringResource(if (analyzing) R.string.analyzing_title else R.string.progress_title), onBack = onBack, offline = !s.online,
        bottomBar = {
            when (s.next) {
                CaseScreen.FACTS -> PrimaryButton(stringResource(R.string.progress_first_results), { onNext(CaseScreen.FACTS) })
                CaseScreen.QUESTIONS -> PrimaryButton(stringResource(R.string.questions_title), { onNext(CaseScreen.QUESTIONS) })
                CaseScreen.RESULT -> PrimaryButton(stringResource(R.string.result_title), { onNext(CaseScreen.RESULT) })
                else -> if (analyzing) SecondaryButton(stringResource(R.string.progress_see_early), onSeeEarly)
            }
            if (!large) SecondaryButton(stringResource(R.string.progress_cancel), onBack)
        },
    ) {
        if (s.reviewRunning || s.caseState == "facts_ready") ReviewRunningBanner()
        Text(stringResource(if (analyzing) R.string.analyzing_body else R.string.progress_body))
        if (s.failed) {
            ErrorBlock(AppError(ErrorCode.RUN_FAILED), onRetry)
        } else s.error?.let { ErrorBlock(it, onRefresh) }
        if (!s.loaded && s.error == null) Loading()
        if (s.steps.isNotEmpty()) {
            val prog = stringResource(R.string.a11y_progress, s.doneCount, s.steps.size)
            LinearProgressIndicator(
                progress = { s.doneCount.toFloat() / s.steps.size },
                modifier = Modifier.fillMaxWidth().semantics { contentDescription = prog },
                color = Rohini.colors.primary, trackColor = MaterialTheme.colorScheme.surfaceVariant,
            )
            Text(prog, style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
                s.steps.forEach { st -> StepRow(stepLabel(st.name), stringResource(stepStatusRes(st.status)), stepStatusKind(st.status)) }
            }
        }
        if (s.loaded) Text(stringResource(R.string.progress_elapsed, s.elapsedS), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (s.slow) NoticeBanner(NoticeKind.Info, stringResource(R.string.progress_slow))
        if (large) SecondaryButton(stringResource(R.string.progress_cancel), onBack)
    }
}

@Composable
fun stepLabel(name: String): String = stringResource(
    when (name) {
        "upload_check" -> R.string.step_upload_check
        "reading" -> R.string.step_reading
        "case_building" -> R.string.step_case_building
        "questions" -> R.string.step_questions
        "interim_review" -> R.string.step_interim_review
        "domain_screen" -> R.string.step_domain_screen
        "deep_review" -> R.string.step_deep_review
        "challenge" -> R.string.step_challenge
        "verify" -> R.string.step_verify
        "ledger" -> R.string.step_ledger
        "compose" -> R.string.step_compose
        else -> R.string.step_final_checks
    },
)

fun stepStatusRes(status: String): Int = when (status) {
    "running" -> R.string.step_status_running
    "done" -> R.string.step_status_done
    "skipped" -> R.string.step_status_skipped
    "failed" -> R.string.step_status_failed
    else -> R.string.step_status_pending
}

fun stepStatusKind(status: String): ChipKind = when (status) {
    "running" -> ChipKind.Progress
    "done" -> ChipKind.Checked
    "skipped" -> ChipKind.NotNeeded
    "failed" -> ChipKind.Failed
    else -> ChipKind.Waiting
}

// ---------------------------------------------------------------- facts

@Composable
fun FactsScreen(vm: FactsViewModel, docNames: Map<String, String>, onDone: () -> Unit, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    var editing by remember { mutableStateOf<Fact?>(null) }
    FactsContent(
        s, vm.readOnly, docNames, onDone, onBack, vm::load, vm::confirm, { f -> editing = f }, vm::reject,
    )
    editing?.let { f ->
        CorrectDialog(f, onDismiss = { editing = null }, onSave = { n, v, u, d -> vm.correct(f.id, n, v, u, d); editing = null })
    }
}

@Composable
fun FactsContent(
    s: FactsUiState, readOnly: Boolean, docNames: Map<String, String>, onDone: () -> Unit, onBack: () -> Unit, onReload: () -> Unit,
    onConfirm: (String) -> Unit, onCorrect: (Fact) -> Unit, onReject: (String) -> Unit,
) {
    AppScaffold(
        stringResource(R.string.facts_title), onBack = onBack, offline = s.fromCache,
        bottomBar = if (!readOnly) ({ PrimaryButton(stringResource(R.string.fact_done), onDone, enabled = !s.loading) }) else null,
    ) {
        // facts_ready: the review is still running in the background, so this is not a final result
        if (readOnly || s.rows.isNotEmpty()) ReviewRunningBanner()
        Text(stringResource(R.string.facts_intro))
        s.loadError?.let { ErrorBlock(it, onReload) }
        when {
            s.loading -> Loading()
            s.rows.isEmpty() && s.loadError == null -> EmptyState(stringResource(R.string.facts_empty))
            else -> {
                if (!readOnly && s.remaining > 0) {
                    StatusChip(stringResource(R.string.fact_remaining, s.remaining), ChipKind.Attention, Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                }
                @Composable
                fun card(row: app.rohini.v2.vm.FactRow) {
                    val src = row.fact.source
                    val page = src?.let {
                        stringResource(R.string.result_source_page, it.documentName?.takeIf { n -> n.isNotBlank() } ?: docNames[it.documentId] ?: stringResource(R.string.source_unknown_file, it.documentId.take(8)), it.page ?: 1)
                    }
                    FactCard(row, page, readOnly, { onConfirm(row.fact.id) }, { onCorrect(row.fact) }, { onReject(row.fact.id) })
                }
                if (s.uncertain.isNotEmpty()) {
                    SectionHeader(stringResource(R.string.facts_uncertain_header))
                    s.uncertain.forEach { card(it) }
                }
                if (s.others.isNotEmpty()) {
                    SectionHeader(stringResource(R.string.facts_other_header))
                    s.others.forEach { card(it) }
                }
            }
        }
    }
}

@Composable
private fun CorrectDialog(f: Fact, onDismiss: () -> Unit, onSave: (String?, String?, String?, String?) -> Unit) {
    var name by remember { mutableStateOf(f.name) }
    var value by remember { mutableStateOf(f.value) }
    var unit by remember { mutableStateOf(f.unit.orEmpty()) }
    var date by remember { mutableStateOf(f.date.orEmpty()) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.fact_correct)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                OutlinedTextField(name, { name = it }, label = { Text(stringResource(R.string.fact_name)) }, singleLine = true)
                OutlinedTextField(value, { value = it }, label = { Text(stringResource(R.string.fact_value)) }, singleLine = true)
                OutlinedTextField(unit, { unit = it }, label = { Text(stringResource(R.string.fact_unit)) }, singleLine = true)
                OutlinedTextField(date, { date = it }, label = { Text(stringResource(R.string.fact_date)) }, singleLine = true)
            }
        },
        confirmButton = { TextButton(onClick = { onSave(name.ifBlank { null }, value.ifBlank { null }, unit.ifBlank { null }, date.ifBlank { null }) }) { Text(stringResource(R.string.btn_save)) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.btn_cancel)) } },
    )
}

// ---------------------------------------------------------------- questions

@Composable
fun QuestionsScreen(vm: QuestionsViewModel, onSubmitted: () -> Unit, onExit: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.submitted) { if (s.submitted) onSubmitted() }
    // Back = previous question; only from the first question does it leave.
    BackHandler(enabled = s.index > 0) { vm.back() }
    QuestionsContent(
        s, onBack = { if (s.index > 0) vm.back() else onExit() }, onReload = vm::load, onSubmit = vm::submit, onNext = vm::next,
        onChoice = vm::toggleChoice, onText = vm::setText,
        onSkip = { vm.skip(); if (s.isLast) vm.submit() }, onSkipAll = vm::skipAll,
    )
}

@Composable
fun QuestionsContent(
    s: QuestionsUiState, onBack: () -> Unit, onReload: () -> Unit, onSubmit: () -> Unit, onNext: () -> Unit,
    onChoice: (String, Boolean) -> Unit, onText: (String) -> Unit, onSkip: () -> Unit, onSkipAll: () -> Unit,
) {
    val q = s.question
    AppScaffold(
        stringResource(R.string.questions_title), onBack = onBack,
        bottomBar = when {
            s.none -> ({ PrimaryButton(stringResource(R.string.btn_continue), onSubmit, loading = s.submitting) })
            q != null -> ({
                PrimaryButton(stringResource(if (s.isLast) R.string.questions_submit else R.string.questions_next), { if (s.isLast) onSubmit() else onNext() }, loading = s.submitting)
            })
            else -> null
        },
    ) {
        s.error?.let { ErrorBlock(it, if (s.questions.isEmpty() && !s.none) onReload else onSubmit) }
        when {
            s.loading -> Loading()
            s.none -> EmptyState(stringResource(R.string.questions_none))
            q != null -> {
                Text(stringResource(R.string.questions_intro), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                val prog = stringResource(R.string.questions_progress, s.index + 1, s.questions.size)
                Text(prog, style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                LinearProgressIndicator(
                    progress = { (s.index + 1).toFloat() / s.questions.size },
                    modifier = Modifier.fillMaxWidth().semantics { contentDescription = prog },
                    color = Rohini.colors.primary, trackColor = MaterialTheme.colorScheme.surfaceVariant,
                )
                QuestionBody(q, s.current.choiceIds, s.current.text, onChoice, onText, isGoal = s.index == 0)
                TextAction(stringResource(R.string.questions_skip), onSkip, enabled = !s.submitting)
                TextAction(stringResource(R.string.questions_skip_all), onSkipAll, enabled = !s.submitting)
            }
        }
    }
}

@Composable
private fun QuestionBody(q: Question, chosen: List<String>, text: String, onChoice: (String, Boolean) -> Unit, onText: (String) -> Unit, isGoal: Boolean) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.m), modifier = Modifier.padding(top = Spacing.xs)) {
        QuestionHeader(q.text, q.why)
        when (q.type) {
            "single" -> q.choices.forEach { c -> ChoiceRow(c.label, c.id in chosen, multi = false, onToggle = { onChoice(c.id, false) }) }
            "multi" -> q.choices.forEach { c -> ChoiceRow(c.label, c.id in chosen, multi = true, onToggle = { onChoice(c.id, true) }) }
            else -> OutlinedTextField(
                text, onText, modifier = Modifier.fillMaxWidth(),
                placeholder = { Text(stringResource(R.string.questions_text_hint)) }, minLines = if (isGoal) 3 else 2,
            )
        }
    }
}
