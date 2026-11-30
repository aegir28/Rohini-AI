package app.rohini.v2.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.rohini.v2.AppGraph
import app.rohini.v2.R
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.domain.UrgentEntry
import app.rohini.v2.vm.CaseListViewModel
import app.rohini.v2.vm.ConsentViewModel
import app.rohini.v2.vm.SettingsViewModel
import app.rohini.v2.vm.SignInViewModel

@Composable
fun SignInScreen(vm: SignInViewModel, language: AppLanguage, onLanguage: (AppLanguage) -> Unit, onDone: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.done) { if (s.done) onDone() }
    AppScaffold(stringResource(R.string.signin_title)) {
        Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineSmall)
        Text(stringResource(R.string.tagline))
        Text(stringResource(R.string.signin_hint))
        LanguagePicker(language, onLanguage)
        s.error?.let {
            if (it.isConnectivity) ErrorBlock(it, null)
            else Text(stringResource(R.string.signin_failed), color = MaterialTheme.colorScheme.error, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
        PrimaryButton(stringResource(R.string.signin_google), vm::signInWithGoogle, loading = s.loading)
        DevLoginSection(onToken = vm::signInWithDevToken)
        Text(stringResource(R.string.disclaimer_short), style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
fun LanguagePicker(current: AppLanguage, onPick: (AppLanguage) -> Unit) {
    Column(Modifier.fillMaxWidth()) {
        Text(stringResource(R.string.settings_language), style = MaterialTheme.typography.titleSmall, modifier = Modifier.semantics { heading() })
        for (l in AppLanguage.entries) {
            val label = stringResource(
                when (l) { AppLanguage.EN -> R.string.language_en; AppLanguage.HI -> R.string.language_hi; AppLanguage.HINGLISH -> R.string.language_hinglish },
            )
            val selectedDesc = stringResource(R.string.a11y_language_selected, label)
            Row(
                Modifier.fillMaxWidth().heightIn(min = 48.dp)
                    .selectable(selected = l == current, role = Role.RadioButton, onClick = { onPick(l) })
                    .semantics { if (l == current) contentDescription = selectedDesc },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                RadioButton(selected = l == current, onClick = null)
                Text(label, modifier = Modifier.padding(start = 12.dp))
            }
        }
    }
}

@Composable
fun ConsentScreen(vm: ConsentViewModel, onDone: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.accepted) { if (s.accepted) onDone() }
    AppScaffold(stringResource(R.string.consent_title)) {
        Surface(color = MaterialTheme.colorScheme.tertiaryContainer, shape = MaterialTheme.shapes.medium) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(stringResource(R.string.synthetic_notice_title), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.synthetic_notice_body))
            }
        }
        Text(stringResource(R.string.consent_body))
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(value = s.checked, role = Role.Checkbox, onValueChange = vm::setChecked),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Checkbox(checked = s.checked, onCheckedChange = null)
            Text(stringResource(R.string.consent_check), modifier = Modifier.padding(start = 12.dp))
        }
        PrimaryButton(stringResource(R.string.consent_continue), vm::accept, enabled = s.checked)
    }
}

@Composable
fun SettingsScreen(vm: SettingsViewModel, graph: AppGraph, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    AppScaffold(stringResource(R.string.settings_title), onBack = onBack) {
        LanguagePicker(s.language, vm::setLanguage)
        Text(stringResource(R.string.language_switch_note), style = MaterialTheme.typography.bodySmall)
        Row(
            Modifier.fillMaxWidth().heightIn(min = 56.dp).toggleable(value = s.flagSecure, role = Role.Switch) { on ->
                vm.setFlagSecure(on); graph.secure.value = on
            },
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            // The text-size setting follows the phone's font size (up to 200%); there is no separate in-app size control.
            Text(stringResource(R.string.settings_hide_screenshots), modifier = Modifier.weight(1f))
            Switch(checked = s.flagSecure, onCheckedChange = null)
        }
        Text(stringResource(R.string.disclaimer_short), style = MaterialTheme.typography.bodySmall)
        DangerButton(stringResource(R.string.signout), vm::askSignOut)
    }
    if (s.confirmSignOut) {
        AlertDialog(
            onDismissRequest = vm::cancelSignOut,
            text = { Text(stringResource(R.string.signout_confirm)) },
            confirmButton = { TextButton(onClick = vm::signOut) { Text(stringResource(R.string.signout)) } },
            dismissButton = { TextButton(onClick = vm::cancelSignOut) { Text(stringResource(R.string.btn_cancel)) } },
        )
    }
}

@Composable
fun CaseListScreen(vm: CaseListViewModel, onOpen: (String) -> Unit, onNew: (String) -> Unit, onSettings: () -> Unit, onSignedOut: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    var deleting by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(s.openNew) { s.openNew?.let { vm.newCaseOpened(); onNew(it) } }
    LaunchedEffect(s.unauthorized) { if (s.unauthorized) onSignedOut() }
    AppScaffold(
        stringResource(R.string.cases_title), offline = !s.online || s.fromCache,
        bottomBar = {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                PrimaryButton(stringResource(R.string.cases_new), vm::newCase, enabled = s.online, loading = s.creating)
                SecondaryButton(stringResource(R.string.settings_title), onSettings)
            }
        },
    ) {
        if (s.justCameOnline) Text(stringResource(R.string.state_back_online), modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        s.error?.let { ErrorBlock(it, vm::refresh) }
        when {
            s.loading && s.cases.isEmpty() -> Loading()
            s.cases.isEmpty() && s.error == null -> {
                Text(stringResource(R.string.cases_empty_title), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.cases_empty_body))
            }
            else -> s.cases.forEachIndexed { i, c ->
                val urgent = c.urgent?.active == true
                Surface(
                    shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp,
                    modifier = Modifier.fillMaxWidth().clickable { onOpen(c.id) },
                ) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(stringResource(R.string.case_default_name, s.cases.size - i), style = MaterialTheme.typography.titleMedium)
                        Text(formatInstant(c.createdAt), style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Chip(stringResource(caseStateRes(c.state)))
                            if (urgent) Chip(stringResource(R.string.case_urgent_tag))
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text(stringResource(R.string.case_documents_count, c.documentCount), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                            TextButton(onClick = { deleting = c.id }, enabled = s.online) { Text(stringResource(R.string.delete_case)) }
                        }
                    }
                }
            }
        }
    }
    deleting?.let { id ->
        DeleteDialog(onConfirm = { vm.delete(id); deleting = null }, onDismiss = { deleting = null })
    }
    if (s.deleteFailed) {
        AlertDialog(
            onDismissRequest = vm::dismissDeleteFailed,
            text = { Text(stringResource(R.string.delete_failed)) },
            confirmButton = { TextButton(onClick = vm::dismissDeleteFailed) { Text(stringResource(R.string.btn_ok)) } },
        )
    }
}

fun caseStateRes(state: String): Int = when (state) {
    "created" -> R.string.case_state_created
    "reading" -> R.string.case_state_reading
    "facts_ready" -> R.string.case_state_facts_ready
    "awaiting_answers" -> R.string.case_state_awaiting_answers
    "analyzing" -> R.string.case_state_analyzing
    "complete" -> R.string.case_state_complete
    "incomplete" -> R.string.case_state_incomplete
    "failed" -> R.string.case_state_failed
    else -> R.string.case_state_created
}

@Composable
fun DeleteDialog(onConfirm: () -> Unit, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.delete_confirm_title)) },
        text = { Text(stringResource(R.string.delete_confirm_body)) },
        // Cancel is the default (first, prominent); the destructive action is the secondary text button in red.
        confirmButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.btn_cancel)) } },
        dismissButton = {
            TextButton(onClick = onConfirm) { Text(stringResource(R.string.delete_confirm_yes), color = MaterialTheme.colorScheme.error) }
        },
    )
}

/** Full-screen urgent-care state (journey 3d). Text is the server message verbatim (bundled fixed text offline). */
@Composable
fun UrgentScreen(entry: UrgentEntry, onContinue: () -> Unit) {
    val ctx = LocalContext.current
    val alert = stringResource(R.string.a11y_urgent_alert)
    Surface(color = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer, modifier = Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(
                stringResource(R.string.urgent_title), style = MaterialTheme.typography.headlineSmall,
                modifier = Modifier.semantics { heading(); contentDescription = alert; liveRegion = LiveRegionMode.Assertive },
            )
            Text(entry.message, style = MaterialTheme.typography.titleMedium)
            PrimaryButton(stringResource(R.string.urgent_call_112), {
                ctx.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:112")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            })
            PrimaryButton(stringResource(R.string.urgent_find_hospital), {
                val i = Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=hospital")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                try { ctx.startActivity(i) } catch (e: Exception) { /* no maps app: the 112 button still works */ }
            })
            SecondaryButton(stringResource(R.string.urgent_continue), onContinue)
        }
    }
}

@Composable
fun UrgentBanner(onClick: () -> Unit) {
    Surface(
        color = MaterialTheme.colorScheme.error, contentColor = MaterialTheme.colorScheme.onError,
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(onClick = onClick),
    ) {
        Text(stringResource(R.string.urgent_banner_short), modifier = Modifier.padding(16.dp, 12.dp), style = MaterialTheme.typography.labelLarge)
    }
}
