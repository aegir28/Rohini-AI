package app.rohini.v2.ui

import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.rohini.v2.R
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Fact
import app.rohini.v2.data.api.Question
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.domain.Limits
import app.rohini.v2.platform.pickedFileFrom
import app.rohini.v2.vm.CaseEntryViewModel
import app.rohini.v2.vm.FactRow
import app.rohini.v2.vm.FactsViewModel
import app.rohini.v2.vm.ProgressViewModel
import app.rohini.v2.vm.QuestionsViewModel
import app.rohini.v2.vm.UploadItem
import app.rohini.v2.vm.UploadPhase
import app.rohini.v2.vm.UploadViewModel
import java.io.File

@Composable
fun CaseEntryScreen(vm: CaseEntryViewModel, onRoute: (CaseScreen) -> Unit, onBackToList: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.screen) { s.screen?.let(onRoute) }
    AppScaffold(stringResource(R.string.app_name), onBack = onBackToList) {
        val err = s.error
        if (err == null) Loading() else {
            ErrorBlock(err, if (s.notFound) null else vm::load)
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
        if (ok && path != null) {
            val uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.captures", File(path))
            pickedFileFrom(ctx.contentResolver, uri)?.let { vm.add(listOf(it)) }
        }
    }
    var cameraRationale by rememberSaveable { mutableStateOf(false) }
    var cameraAccepted by rememberSaveable { mutableStateOf(false) }
    fun launchCamera() {
        val dir = File(ctx.cacheDir, "captures").apply { mkdirs() }
        val f = File(dir, "photo-${System.currentTimeMillis()}.jpg")
        pendingPhoto = f.absolutePath
        camera.launch(FileProvider.getUriForFile(ctx, "${ctx.packageName}.captures", f))
    }
    var removing by remember { mutableStateOf<UploadItem?>(null) }

    AppScaffold(
        stringResource(R.string.upload_title), onBack = onBack, offline = !s.online,
        bottomBar = {
            Column(Modifier.padding(16.dp)) {
                PrimaryButton(stringResource(R.string.upload_start), vm::start, enabled = s.canStart, loading = s.starting)
            }
        },
    ) {
        Text(stringResource(R.string.upload_hint, Limits.MAX_FILES, (Limits.MAX_FILE_BYTES / (1024 * 1024)).toInt()))
        Text(stringResource(R.string.upload_tip_photo), style = MaterialTheme.typography.bodySmall)
        val cam = stringResource(R.string.a11y_camera_button); val gal = stringResource(R.string.a11y_gallery_button); val pd = stringResource(R.string.a11y_pdf_button)
        SecondaryButton(stringResource(R.string.upload_camera), { if (cameraAccepted) launchCamera() else cameraRationale = true }, enabled = s.online,
            modifier = Modifier.semantics { contentDescription = cam })
        SecondaryButton(stringResource(R.string.upload_gallery), { gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }, enabled = s.online,
            modifier = Modifier.semantics { contentDescription = gal })
        SecondaryButton(stringResource(R.string.upload_pdf), { pdf.launch(arrayOf("application/pdf")) }, enabled = s.online,
            modifier = Modifier.semantics { contentDescription = pd })
        if (!s.online) Text(stringResource(R.string.err_no_network), style = MaterialTheme.typography.bodySmall)
        s.error?.let { ErrorBlock(it, vm::dismissError, retryLabel = stringResource(R.string.btn_ok)) }
        if (s.items.isEmpty()) Text(stringResource(R.string.upload_empty_hint))
        s.items.forEach { item -> UploadRow(item, onRemove = { if (item.doc != null) removing = item else vm.remove(item.key) }, onRetake = {
            vm.remove(item.key); cameraRationale = !cameraAccepted; if (cameraAccepted) launchCamera()
        }) }
        OutlinedTextField(
            value = s.goal, onValueChange = vm::setGoal, modifier = Modifier.fillMaxWidth(),
            label = { Text(stringResource(R.string.upload_goal_label)) },
            placeholder = { Text(stringResource(R.string.upload_goal_hint)) },
        )
        Text(stringResource(R.string.progress_body), style = MaterialTheme.typography.bodySmall)
    }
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
            confirmButton = { TextButton(onClick = { vm.remove(item.key); removing = null }) { Text(stringResource(R.string.upload_remove)) } },
            dismissButton = { TextButton(onClick = { removing = null }) { Text(stringResource(R.string.btn_cancel)) } },
        )
    }
}

@Composable
private fun UploadRow(item: UploadItem, onRemove: () -> Unit, onRetake: () -> Unit) {
    Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val status = when (item.phase) {
                UploadPhase.UPLOADING -> stringResource(R.string.upload_uploading, item.name)
                UploadPhase.CHECKING -> stringResource(R.string.upload_checking, item.name)
                UploadPhase.OK -> stringResource(R.string.upload_ok, item.name)
                UploadPhase.REJECTED -> item.name
            }
            Text(status, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            if (item.phase == UploadPhase.REJECTED) {
                Text(stringResource(R.string.upload_rejected_title), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.error)
                Text(if (item.readFailed) stringResource(R.string.doc_status_failed) else errorTextFor(item.error ?: ErrorCode.UNKNOWN))
                if (item.error != ErrorCode.NOT_SYNTHETIC) Text(stringResource(R.string.upload_rejected_other), style = MaterialTheme.typography.bodySmall)
            }
            if (item.poorQuality) {
                Text(stringResource(R.string.upload_poor_quality))
                SecondaryButton(stringResource(R.string.upload_retake), onRetake)
            }
            val rm = stringResource(R.string.a11y_remove_file, item.name)
            TextButton(onClick = onRemove, modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = rm }) {
                Text(stringResource(R.string.upload_remove))
            }
        }
    }
}

// ---------------------------------------------------------------- progress

@Composable
fun ProgressScreen(vm: ProgressViewModel, onNext: (CaseScreen) -> Unit, onSeeEarly: () -> Unit, onBack: () -> Unit, onUnauthorized: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.unauthorized) { if (s.unauthorized) onUnauthorized() }
    val analyzing = s.caseState == "analyzing"
    AppScaffold(
        stringResource(if (analyzing) R.string.analyzing_title else R.string.progress_title), onBack = onBack, offline = !s.online,
    ) {
        if (s.reviewRunning || s.caseState == "facts_ready") ReviewRunningRibbon()
        Text(stringResource(if (analyzing) R.string.analyzing_body else R.string.progress_body))
        if (s.failed) {
            ErrorBlock(app.rohini.v2.data.api.AppError(ErrorCode.RUN_FAILED), vm::retry)
        } else s.error?.let { ErrorBlock(it, vm::refreshNow) }
        if (!s.loaded && s.error == null) Loading()
        if (s.steps.isNotEmpty()) {
            val prog = stringResource(R.string.a11y_progress, s.doneCount, s.steps.size)
            Text(prog, style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            s.steps.forEach { st ->
                val label = stepLabel(st.name)
                val statusLabel = stringResource(stepStatusRes(st.status))
                Row(Modifier.fillMaxWidth().heightIn(min = 40.dp).semantics(mergeDescendants = true) {}, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Chip(statusLabel)
                    Text(label, Modifier.weight(1f))
                }
            }
        }
        if (s.loaded) Text(stringResource(R.string.progress_elapsed, s.elapsedS), style = MaterialTheme.typography.bodySmall)
        if (s.slow) Text(stringResource(R.string.progress_slow))
        when (s.next) {
            CaseScreen.FACTS -> PrimaryButton(stringResource(R.string.progress_first_results), { onNext(CaseScreen.FACTS) })
            CaseScreen.QUESTIONS -> PrimaryButton(stringResource(R.string.questions_title), { onNext(CaseScreen.QUESTIONS) })
            CaseScreen.RESULT -> PrimaryButton(stringResource(R.string.result_title), { onNext(CaseScreen.RESULT) })
            else -> if (analyzing) SecondaryButton(stringResource(R.string.progress_see_early), onSeeEarly)
        }
        SecondaryButton(stringResource(R.string.progress_cancel), onBack)
    }
}

@Composable
fun ReviewRunningRibbon() {
    Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp)) {
            Text(stringResource(R.string.review_running_label), style = MaterialTheme.typography.titleSmall)
            Text(stringResource(R.string.review_running_note), style = MaterialTheme.typography.bodySmall)
        }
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

// ---------------------------------------------------------------- facts

@Composable
fun FactsScreen(vm: FactsViewModel, docNames: Map<String, String>, onDone: () -> Unit, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    var editing by remember { mutableStateOf<Fact?>(null) }
    AppScaffold(
        stringResource(R.string.facts_title), onBack = onBack, offline = s.fromCache,
        bottomBar = {
            if (!vm.readOnly) Column(Modifier.padding(16.dp)) { PrimaryButton(stringResource(R.string.fact_done), onDone, enabled = !s.loading) }
        },
    ) {
        if (vm.readOnly) ReviewRunningRibbon() else if (s.rows.isNotEmpty()) ReviewRunningRibbonIfNeeded()
        Text(stringResource(R.string.facts_intro))
        s.loadError?.let { ErrorBlock(it, vm::load) }
        when {
            s.loading -> Loading()
            s.rows.isEmpty() && s.loadError == null -> Text(stringResource(R.string.facts_empty))
            else -> {
                if (!vm.readOnly && s.remaining > 0) Text(stringResource(R.string.fact_remaining, s.remaining), style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                if (s.uncertain.isNotEmpty()) {
                    SectionTitle(stringResource(R.string.facts_uncertain_header))
                    s.uncertain.forEach { FactCard(it, docNames, vm.readOnly, vm::confirm, { f -> editing = f }, vm::reject) }
                }
                if (s.others.isNotEmpty()) {
                    SectionTitle(stringResource(R.string.facts_other_header))
                    s.others.forEach { FactCard(it, docNames, vm.readOnly, vm::confirm, { f -> editing = f }, vm::reject) }
                }
            }
        }
    }
    editing?.let { f ->
        CorrectDialog(f, onDismiss = { editing = null }, onSave = { n, v, u, d -> vm.correct(f.id, n, v, u, d); editing = null })
    }
}

@Composable private fun ReviewRunningRibbonIfNeeded() { /* facts_ready: the review is still running in the background */ ReviewRunningRibbon() }

@Composable
private fun FactCard(row: FactRow, docNames: Map<String, String>, readOnly: Boolean, onConfirm: (String) -> Unit, onCorrect: (Fact) -> Unit, onReject: (String) -> Unit) {
    val f = row.fact
    var showSource by remember { mutableStateOf(false) }
    val statusText = stringResource(
        when { row.decision == "reject" -> R.string.fact_reject; f.status == "verified" -> R.string.fact_status_verified; f.status == "user_reported" -> R.string.fact_status_user_reported; else -> R.string.fact_status_uncertain },
    )
    val readout = listOfNotNull(f.name, f.value, f.unit).joinToString(", ") + ", " + statusText
    Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Column(Modifier.semantics(mergeDescendants = true) { contentDescription = readout }) {
                Text(f.name, style = MaterialTheme.typography.titleMedium)
                Text(listOfNotNull(f.value, f.unit).joinToString(" "))
                f.date?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                f.refRange?.let { Text(stringResource(R.string.fact_ref_range, it), style = MaterialTheme.typography.bodySmall) }
                Chip(statusText)
            }
            row.error?.let { ErrorBlock(it, null) }
            if (row.pendingSync && row.error == null) Text(stringResource(R.string.fact_saved), style = MaterialTheme.typography.bodySmall)
            if (!readOnly && !row.decided) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SecondaryButton(stringResource(R.string.fact_confirm), { onConfirm(f.id) }, Modifier.weight(1f))
                    SecondaryButton(stringResource(R.string.fact_correct), { onCorrect(f) }, Modifier.weight(1f))
                }
                SecondaryButton(stringResource(R.string.fact_reject), { onReject(f.id) })
            } else if (!readOnly && row.pendingSync) {
                TextButton(onClick = { onConfirm(f.id) }) { Text(stringResource(R.string.btn_retry)) }
            } else if (row.decided) Text(stringResource(R.string.fact_saved), style = MaterialTheme.typography.bodySmall)
            f.source?.let { src ->
                TextButton(onClick = { showSource = !showSource }, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.fact_show_source)) }
                if (showSource) {
                    Text(stringResource(R.string.result_source_page, docNames[src.documentId] ?: stringResource(R.string.source_unknown_file, src.documentId.take(8)), src.page ?: 1))
                    Text(stringResource(R.string.result_source_quote, src.exactText))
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
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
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
    AppScaffold(stringResource(R.string.questions_title), onBack = { if (s.index > 0) vm.back() else onExit() }) {
        s.error?.let { ErrorBlock(it, if (s.questions.isEmpty() && !s.none) vm::load else vm::submit) }
        val q = s.question
        when {
            s.loading -> Loading()
            s.none -> {
                Text(stringResource(R.string.questions_none))
                PrimaryButton(stringResource(R.string.btn_continue), vm::submit, loading = s.submitting)
            }
            q != null -> {
                Text(stringResource(R.string.questions_intro), style = MaterialTheme.typography.bodySmall)
                Text(stringResource(R.string.questions_progress, s.index + 1, s.questions.size), style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
                QuestionBody(q, s.current.choiceIds, s.current.text, vm::toggleChoice, vm::setText, isGoal = s.index == 0)
                PrimaryButton(
                    stringResource(if (s.isLast) R.string.questions_submit else R.string.questions_next),
                    { if (s.isLast) vm.submit() else vm.next() }, loading = s.submitting,
                )
                SecondaryButton(stringResource(R.string.questions_skip), { vm.skip(); if (s.isLast) vm.submit() }, enabled = !s.submitting)
                SecondaryButton(stringResource(R.string.questions_skip_all), vm::skipAll, enabled = !s.submitting)
            }
        }
    }
}

@Composable
private fun QuestionBody(q: Question, chosen: List<String>, text: String, onChoice: (String, Boolean) -> Unit, onText: (String) -> Unit, isGoal: Boolean) {
    Text(q.text, style = MaterialTheme.typography.titleMedium)
    if (q.why.isNotBlank()) {
        Text(stringResource(R.string.questions_why), style = MaterialTheme.typography.labelMedium)
        Text(q.why, style = MaterialTheme.typography.bodySmall)
    }
    when (q.type) {
        "single" -> q.choices.forEach { c ->
            Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(value = c.id in chosen, role = Role.RadioButton) { onChoice(c.id, false) }, verticalAlignment = Alignment.CenterVertically) {
                RadioButton(selected = c.id in chosen, onClick = null); Text(c.label, Modifier.padding(start = 12.dp))
            }
        }
        "multi" -> q.choices.forEach { c ->
            Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(value = c.id in chosen, role = Role.Checkbox) { onChoice(c.id, true) }, verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = c.id in chosen, onCheckedChange = null); Text(c.label, Modifier.padding(start = 12.dp))
            }
        }
        else -> OutlinedTextField(text, onText, modifier = Modifier.fillMaxWidth(), placeholder = { Text(stringResource(R.string.questions_text_hint)) }, minLines = if (isGoal) 3 else 2)
    }
}
