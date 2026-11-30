@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package app.rohini.v2.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.Box
import android.content.ActivityNotFoundException
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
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
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.domain.UrgentEntry
import app.rohini.v2.ui.components.AppScaffold
import app.rohini.v2.ui.components.ChipKind
import app.rohini.v2.ui.components.ChoiceRow
import app.rohini.v2.ui.components.DangerButton
import app.rohini.v2.ui.components.EmptyState
import app.rohini.v2.ui.components.ErrorBlock
import app.rohini.v2.ui.components.Loading
import app.rohini.v2.ui.components.NoticeBanner
import app.rohini.v2.ui.components.NoticeKind
import app.rohini.v2.ui.components.PrimaryButton
import app.rohini.v2.ui.components.RCard
import app.rohini.v2.ui.components.SecondaryButton
import app.rohini.v2.ui.components.SectionHeader
import app.rohini.v2.ui.components.StatusChip
import app.rohini.v2.ui.components.TextAction
import app.rohini.v2.ui.components.isLargeText
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing
import app.rohini.v2.vm.CaseListUiState
import app.rohini.v2.vm.CaseListViewModel
import app.rohini.v2.vm.ConsentUiState
import app.rohini.v2.vm.ConsentViewModel
import app.rohini.v2.vm.SettingsUiState
import app.rohini.v2.vm.SettingsViewModel
import app.rohini.v2.vm.SignInUiState
import app.rohini.v2.vm.SignInViewModel

// ---------------------------------------------------------------- sign-in

@Composable
fun SignInScreen(vm: SignInViewModel, language: AppLanguage, onLanguage: (AppLanguage) -> Unit, onDone: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.done) { if (s.done) onDone() }
    SignInContent(s, language, onLanguage, vm::signInWithGoogle) { DevLoginSection(onToken = vm::signInWithDevToken) }
}

@Composable
fun SignInContent(s: SignInUiState, language: AppLanguage, onLanguage: (AppLanguage) -> Unit, onSignIn: () -> Unit, extra: @Composable () -> Unit = {}) {
    AppScaffold(
        stringResource(R.string.signin_title),
        bottomBar = {
            PrimaryButton(stringResource(R.string.signin_google), onSignIn, loading = s.loading)
            Text(stringResource(R.string.disclaimer_short), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        },
    ) {
        Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineMedium, color = Rohini.colors.primary, modifier = Modifier.semantics { heading() })
        Text(stringResource(R.string.tagline), style = MaterialTheme.typography.titleMedium)
        Text(stringResource(R.string.signin_hint), color = MaterialTheme.colorScheme.onSurfaceVariant)
        LanguagePicker(language, onLanguage)
        s.error?.let {
            if (it.isConnectivity) ErrorBlock(it, null)
            else NoticeBanner(NoticeKind.Caution, stringResource(R.string.signin_failed), live = true)
        }
        extra()
    }
}

@Composable
fun LanguagePicker(current: AppLanguage, onPick: (AppLanguage) -> Unit) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
        SectionHeader(stringResource(R.string.settings_language))
        for (l in AppLanguage.entries) {
            val label = stringResource(
                when (l) { AppLanguage.EN -> R.string.language_en; AppLanguage.HI -> R.string.language_hi; AppLanguage.HINGLISH -> R.string.language_hinglish },
            )
            val selectedDesc = stringResource(R.string.a11y_language_selected, label)
            ChoiceRow(label, selected = l == current, multi = false, onToggle = { onPick(l) }, contentDesc = if (l == current) selectedDesc else null)
        }
    }
}

// ---------------------------------------------------------------- consent

@Composable
fun ConsentScreen(vm: ConsentViewModel, onDone: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(s.accepted) { if (s.accepted) onDone() }
    ConsentContent(s, vm::setChecked, vm::accept)
}

@Composable
fun ConsentContent(s: ConsentUiState, onChecked: (Boolean) -> Unit, onAccept: () -> Unit) {
    AppScaffold(
        stringResource(R.string.consent_title),
        bottomBar = { PrimaryButton(stringResource(R.string.consent_continue), onAccept, enabled = s.checked) },
    ) {
        NoticeBanner(NoticeKind.Info, stringResource(R.string.synthetic_notice_body), title = stringResource(R.string.synthetic_notice_title))
        Text(stringResource(R.string.consent_body))
        ChoiceRow(stringResource(R.string.consent_check), selected = s.checked, multi = true, onToggle = { onChecked(!s.checked) })
    }
}

// ---------------------------------------------------------------- settings

@Composable
fun SettingsScreen(vm: SettingsViewModel, graph: AppGraph, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    SettingsContent(
        s, onBack, vm::setLanguage, { on -> vm.setFlagSecure(on); graph.secure.value = on },
        vm::askSignOut, vm::signOut, vm::cancelSignOut,
    )
}

@Composable
fun SettingsContent(
    s: SettingsUiState, onBack: () -> Unit, onLanguage: (AppLanguage) -> Unit, onSecure: (Boolean) -> Unit,
    onAskSignOut: () -> Unit, onSignOut: () -> Unit, onCancelSignOut: () -> Unit,
) {
    AppScaffold(stringResource(R.string.settings_title), onBack = onBack) {
        LanguagePicker(s.language, onLanguage)
        Text(stringResource(R.string.language_switch_note), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        // The text-size setting follows the phone's font size (up to 200%); there is no separate in-app size control.
        RCard {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 56.dp).toggleable(value = s.flagSecure, role = Role.Switch, onValueChange = onSecure),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.m),
            ) {
                Text(stringResource(R.string.settings_hide_screenshots), modifier = Modifier.weight(1f))
                Switch(checked = s.flagSecure, onCheckedChange = null)
            }
        }
        Text(stringResource(R.string.disclaimer_short), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        DangerButton(stringResource(R.string.signout), onAskSignOut)
    }
    if (s.confirmSignOut) {
        AlertDialog(
            onDismissRequest = onCancelSignOut,
            text = { Text(stringResource(R.string.signout_confirm)) },
            confirmButton = { TextButton(onClick = onCancelSignOut) { Text(stringResource(R.string.btn_cancel)) } },
            dismissButton = { TextButton(onClick = onSignOut) { Text(stringResource(R.string.signout), color = Rohini.colors.danger) } },
        )
    }
}

// ---------------------------------------------------------------- case list

@Composable
fun CaseListScreen(vm: CaseListViewModel, onOpen: (String) -> Unit, onNew: (String) -> Unit, onSettings: () -> Unit, onSignedOut: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    var deleting by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(s.openNew) { s.openNew?.let { vm.newCaseOpened(); onNew(it) } }
    LaunchedEffect(s.unauthorized) { if (s.unauthorized) onSignedOut() }
    CaseListContent(s, onOpen, vm::newCase, onSettings, vm::refresh, onDelete = { deleting = it })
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

@Composable
fun CaseListContent(s: CaseListUiState, onOpen: (String) -> Unit, onNew: () -> Unit, onSettings: () -> Unit, onRefresh: () -> Unit, onDelete: (String) -> Unit) {
    val large = isLargeText() // at large text sizes secondary actions move into the scrolling content so the bottom bar stays small
    AppScaffold(
        stringResource(R.string.cases_title), offline = !s.online || s.fromCache,
        bottomBar = {
            PrimaryButton(stringResource(R.string.cases_new), onNew, enabled = s.online, loading = s.creating)
            if (!large) SecondaryButton(stringResource(R.string.settings_title), onSettings)
        },
    ) {
        if (s.justCameOnline) NoticeBanner(NoticeKind.Info, stringResource(R.string.state_back_online), live = true)
        s.error?.let { ErrorBlock(it, onRefresh) }
        when {
            s.loading && s.cases.isEmpty() -> Loading()
            s.cases.isEmpty() && s.error == null ->
                EmptyState(stringResource(R.string.cases_empty_title), stringResource(R.string.cases_empty_body))
            else -> s.cases.forEachIndexed { i, c ->
                val urgent = c.urgent?.active == true
                val name = stringResource(R.string.case_default_name, s.cases.size - i)
                val stateText = stringResource(caseStateRes(c.state))
                val urgentText = stringResource(R.string.case_urgent_tag)
                val files = stringResource(R.string.case_documents_count, c.documentCount)
                val open = stringResource(R.string.case_open)
                Surface(
                    shape = MaterialTheme.shapes.medium, color = MaterialTheme.colorScheme.surface,
                    border = if (urgent) BorderStroke(2.dp, Rohini.colors.urgentStrong) else BorderStroke(1.dp, MaterialTheme.colorScheme.surfaceVariant),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(Modifier.padding(Spacing.l), verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                        Column(
                            Modifier.fillMaxWidth().heightIn(min = Spacing.target)
                                .clickable(onClickLabel = open) { onOpen(c.id) }
                                .semantics(mergeDescendants = true) {
                                    contentDescription = listOf(name, formatInstant(c.createdAt), stateText, if (urgent) urgentText else null, files).filterNotNull().joinToString(", ")
                                },
                            verticalArrangement = Arrangement.spacedBy(Spacing.xs),
                        ) {
                            Text(name, style = MaterialTheme.typography.titleMedium)
                            Text(formatInstant(c.createdAt), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.s), verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
                                StatusChip(stateText, if (urgent) ChipKind.Neutral else caseStateKind(c.state))
                                if (urgent) StatusChip(urgentText, ChipKind.Urgent)
                            }
                            Text(files, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        TextAction(stringResource(R.string.delete_case), { onDelete(c.id) }, enabled = s.online, quiet = true)
                    }
                }
            }
        }
        if (large) SecondaryButton(stringResource(R.string.settings_title), onSettings)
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

fun caseStateKind(state: String): ChipKind = when (state) {
    "reading", "analyzing" -> ChipKind.Progress
    "facts_ready", "awaiting_answers", "incomplete" -> ChipKind.Attention
    "complete" -> ChipKind.Checked
    "failed" -> ChipKind.Failed
    else -> ChipKind.Waiting
}

@Composable
fun DeleteDialog(onConfirm: () -> Unit, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.delete_confirm_title)) },
        text = { Text(stringResource(R.string.delete_confirm_body)) },
        // Cancel is the default (first, prominent); the destructive action is the secondary text button in red.
        confirmButton = { TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = Spacing.target)) { Text(stringResource(R.string.btn_cancel)) } },
        dismissButton = {
            TextButton(onClick = onConfirm, modifier = Modifier.heightIn(min = Spacing.target)) {
                Text(stringResource(R.string.delete_confirm_yes), color = Rohini.colors.danger)
            }
        },
    )
}

// ---------------------------------------------------------------- urgent care

/** Full-screen urgent-care state (journey 3d). Text is the server message verbatim (bundled fixed text offline). */
@Composable
fun UrgentScreen(entry: UrgentEntry, onContinue: () -> Unit) {
    val ctx = LocalContext.current
    var noDialer by remember { mutableStateOf(false) }
    Box(Modifier.fillMaxSize()) {
    UrgentContent(
        entry.message,
        onCall = {
            try { ctx.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:112")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            catch (e: ActivityNotFoundException) { noDialer = true } // tablet / no dialer: show the number as text instead of crashing
        },
        onFindHospital = {
            val i = Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=hospital")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            try { ctx.startActivity(i) } catch (e: Exception) { /* no maps app: the 112 button still works */ }
        },
        onContinue = onContinue,
    )
    if (noDialer) {
        Surface(
            color = MaterialTheme.colorScheme.surface, contentColor = MaterialTheme.colorScheme.onSurface, tonalElevation = 6.dp,
            modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth().safeDrawingPadding().padding(Spacing.l)
                .semantics { liveRegion = LiveRegionMode.Assertive },
        ) { Text(stringResource(R.string.urgent_call_112), style = MaterialTheme.typography.headlineSmall, modifier = Modifier.padding(Spacing.l)) }
    }
    }
}

/**
 * Firm and calm: a solid urgent colour block with a warning icon and the words, the approved text in a bordered card,
 * two big actions, and a smaller "continue" that says nothing reassuring. No animation, no exclamation marks.
 */
@Composable
fun UrgentContent(message: String, onCall: () -> Unit, onFindHospital: () -> Unit, onContinue: () -> Unit) {
    val c = Rohini.colors
    val alert = stringResource(R.string.a11y_urgent_alert)
    Surface(color = c.urgentContainer, contentColor = c.onUrgentContainer, modifier = Modifier.fillMaxSize()) {
        Column(
            Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(Spacing.xl),
            verticalArrangement = Arrangement.spacedBy(Spacing.l),
        ) {
            Row(
                Modifier.semantics(mergeDescendants = true) { heading(); contentDescription = alert; liveRegion = LiveRegionMode.Assertive },
                horizontalArrangement = Arrangement.spacedBy(Spacing.m), verticalAlignment = Alignment.Top,
            ) {
                Icon(Icons.Filled.Warning, null, Modifier.size(36.dp), tint = c.urgentStrong)
                Text(stringResource(R.string.urgent_title), style = MaterialTheme.typography.headlineSmall, modifier = Modifier.weight(1f))
            }
            Surface(
                shape = MaterialTheme.shapes.medium, color = MaterialTheme.colorScheme.surface, contentColor = c.onSurface,
                border = BorderStroke(2.dp, c.urgentStrong), modifier = Modifier.fillMaxWidth(),
            ) {
                Text(message, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(Spacing.l))
            }
            androidx.compose.material3.Button(
                onClick = onCall, modifier = Modifier.fillMaxWidth().heightIn(min = 64.dp), shape = MaterialTheme.shapes.medium,
                colors = androidx.compose.material3.ButtonDefaults.buttonColors(containerColor = c.urgentStrong, contentColor = c.onUrgentStrong),
            ) { Text(stringResource(R.string.urgent_call_112), style = MaterialTheme.typography.titleMedium) }
            PrimaryButton(stringResource(R.string.urgent_find_hospital), onFindHospital)
            SecondaryButton(stringResource(R.string.urgent_continue), onContinue)
        }
    }
}
