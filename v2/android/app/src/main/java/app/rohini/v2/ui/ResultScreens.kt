package app.rohini.v2.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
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
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.rohini.v2.R
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.ResultItem
import app.rohini.v2.data.api.ShareInfo
import app.rohini.v2.data.api.SourceRef
import app.rohini.v2.domain.SectionView
import app.rohini.v2.domain.sourcesFor
import app.rohini.v2.ui.components.AppScaffold
import app.rohini.v2.ui.components.ChipKind
import app.rohini.v2.ui.components.EmptyState
import app.rohini.v2.ui.components.ErrorBlock
import app.rohini.v2.ui.components.IncompleteBanner
import app.rohini.v2.ui.components.Loading
import app.rohini.v2.ui.components.NoticeBanner
import app.rohini.v2.ui.components.NoticeKind
import app.rohini.v2.ui.components.PrimaryButton
import app.rohini.v2.ui.components.RCard
import app.rohini.v2.ui.components.SecondaryButton
import app.rohini.v2.ui.components.SectionHeader
import app.rohini.v2.ui.components.SourceBlock
import app.rohini.v2.ui.components.StatusChip
import app.rohini.v2.ui.components.TextAction
import app.rohini.v2.ui.components.isLargeText
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing
import app.rohini.v2.vm.ChatUiState
import app.rohini.v2.vm.ChatViewModel
import app.rohini.v2.vm.ResultUiState
import app.rohini.v2.vm.ResultViewModel
import app.rohini.v2.vm.ShareUiState
import app.rohini.v2.vm.ShareViewModel

// ---------------------------------------------------------------- result

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ResultScreen(
    vm: ResultViewModel, docNames: Map<String, String>,
    onBackToList: () -> Unit, onNotReady: () -> Unit, onRetried: () -> Unit,
    onChat: () -> Unit, onShare: (Boolean) -> Unit, onDeleted: () -> Unit,
) {
    val s by vm.state.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    LaunchedEffect(s.notReady) { if (s.notReady) onNotReady() }
    LaunchedEffect(s.deleted) { if (s.deleted) onDeleted() }
    LaunchedEffect(s.retried) { if (s.retried) onRetried() }
    var sources by remember { mutableStateOf<List<SourceRef>?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    var confirmShare by remember { mutableStateOf(false) }
    var copied by remember { mutableStateOf(false) }

    ResultContent(
        s, docNames, copied, onBackToList, vm::load, vm::retry, onSources = { sources = it },
        onCopy = {
            (ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("questions", s.questionsText))
            copied = true
        },
        onShare = { if (s.incomplete) confirmShare = true else onShare(false) },
        onChat = onChat, onDelete = { confirmDelete = true },
    )
    sources?.let { list ->
        ModalBottomSheet(onDismissRequest = { sources = null }) { SourcesSheetContent(list, docNames) { sources = null } }
    }
    if (confirmDelete) DeleteDialog(onConfirm = { confirmDelete = false; vm.delete() }, onDismiss = { confirmDelete = false })
    if (confirmShare) {
        AlertDialog(
            onDismissRequest = { confirmShare = false },
            title = { Text(stringResource(R.string.result_incomplete_title)) },
            text = { Text(stringResource(R.string.result_incomplete_body)) },
            confirmButton = { TextButton(onClick = { confirmShare = false; onShare(true) }) { Text(stringResource(R.string.btn_continue)) } },
            dismissButton = { TextButton(onClick = { confirmShare = false }) { Text(stringResource(R.string.btn_cancel)) } },
        )
    }
}

@Composable
fun ResultContent(
    s: ResultUiState, docNames: Map<String, String>, copied: Boolean, onBackToList: () -> Unit, onReload: () -> Unit, onRetry: () -> Unit,
    onSources: (List<SourceRef>) -> Unit, onCopy: () -> Unit, onShare: () -> Unit, onChat: () -> Unit, onDelete: () -> Unit,
    initiallyExpanded: Boolean = false,
) {
    val r = s.result
    val large = isLargeText()
    AppScaffold(
        stringResource(R.string.result_title), onBack = onBackToList, offline = !s.online || s.fromCache,
        bottomBar = if (r != null) ({
            val shareDesc = stringResource(R.string.a11y_share_button)
            PrimaryButton(stringResource(R.string.share_title), onShare, enabled = s.online, modifier = Modifier.semantics { contentDescription = shareDesc })
            if (!large) SecondaryButton(stringResource(R.string.chat_title), onChat, enabled = s.online)
            if (!s.online) Text(stringResource(R.string.chat_unavailable_offline), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }) else null,
    ) {
        if (s.loading) Loading()
        s.error?.let { ErrorBlock(it, if (s.notFound) null else onReload) }
        if (s.fromCache) {
            NoticeBanner(
                NoticeKind.Info, stringResource(R.string.result_cached_note), title = stringResource(R.string.result_cached_label, formatInstant(s.savedAt)),
            )
        }
        if (r != null) {
            // urgent card is shown by the app-level overlay and the pinned UrgentBanner above every screen of this case
            if (s.incomplete) IncompleteBanner(onRetry, retrying = s.retrying, retryEnabled = s.online)
            Text(stringResource(R.string.result_for_doctor), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (s.allEmpty) EmptyState(stringResource(R.string.section_empty))
            s.sections.forEach { sec -> SectionCard(sec, r, onSources, initiallyExpanded) }
            if (r.topQuestions.isNotEmpty()) {
                SectionHeader(stringResource(R.string.top_questions_title))
                r.topQuestions.forEachIndexed { i, q ->
                    RCard {
                        Text("${i + 1}. ${q.text}", style = MaterialTheme.typography.titleSmall)
                        if (q.whyAsk.isNotBlank()) Text(stringResource(R.string.top_questions_why) + ": " + q.whyAsk, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        couldChangeRes(q.couldChange)?.let { StatusChip(stringResource(it), ChipKind.Neutral) }
                    }
                }
                SecondaryButton(stringResource(if (copied) R.string.result_copied else R.string.result_copy_questions), onCopy)
            }
            // footer: screen note, disclaimer (server text), then the delete action
            if (r.screenNote.isNotBlank()) {
                SectionHeader(stringResource(R.string.result_screen_note_title))
                Text(r.screenNote, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (r.disclaimer.isNotBlank()) Text(r.disclaimer, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (large) SecondaryButton(stringResource(R.string.chat_title), onChat, enabled = s.online)
            val delDesc = stringResource(R.string.a11y_delete_button)
            TextAction(stringResource(R.string.delete_case), onDelete, Modifier.semantics { contentDescription = delDesc }, enabled = s.online, destructive = true)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SourcesSheetContent(list: List<SourceRef>, docNames: Map<String, String>, onClose: () -> Unit) {
    Column(Modifier.padding(Spacing.l), verticalArrangement = Arrangement.spacedBy(Spacing.m)) {
        SectionHeader(stringResource(R.string.result_sources))
        list.forEach { src ->
            SourceBlock(
                stringResource(R.string.result_source_page, src.documentName?.takeIf { it.isNotBlank() } ?: docNames[src.documentId] ?: stringResource(R.string.source_unknown_file, src.documentId.take(8)), src.page ?: 1),
                stringResource(R.string.result_source_quote, src.exactText),
            )
        }
        SecondaryButton(stringResource(R.string.btn_close), onClose)
    }
}

fun couldChangeRes(key: String?): Int? = when (key) {
    "urgency" -> R.string.could_change_urgency
    "understanding" -> R.string.could_change_understanding
    "tests" -> R.string.could_change_tests
    "treatment_discussion" -> R.string.could_change_treatment_discussion
    else -> null
}

fun sectionTitleRes(id: String): Int? = when (id) {
    "attention" -> R.string.section_attention
    "connections" -> R.string.section_connections
    "changes" -> R.string.section_changes
    "conflicts_missing" -> R.string.section_conflicts_missing
    "possibilities" -> R.string.section_possibilities
    "next_steps" -> R.string.section_next_steps
    else -> null
}

/** Simple view = the summary only; "See details" expands the items; sources are one tap from each item. */
@Composable
private fun SectionCard(sec: SectionView, result: Result, onSources: (List<SourceRef>) -> Unit, initiallyExpanded: Boolean) {
    var expanded by remember { mutableStateOf(initiallyExpanded) }
    val title = sectionTitleRes(sec.id)?.let { stringResource(it) } ?: sec.serverTitle
    val expandDesc = stringResource(if (expanded) R.string.a11y_collapse else R.string.a11y_expand)
    RCard {
        SectionHeader(title, Modifier.padding(top = 0.dp))
        if (sec.summary.isNotBlank()) Text(sec.summary)
        if (sec.items.isNotEmpty()) {
            TextAction(
                stringResource(if (expanded) R.string.result_hide_details else R.string.result_details), { expanded = !expanded },
                Modifier.semantics { contentDescription = "$title, $expandDesc"; stateDescription = expandDesc },
            )
            if (expanded) sec.items.forEach { item -> ItemRow(item, result, onSources) }
        }
    }
}

@Composable
private fun ItemRow(item: ResultItem, result: Result, onSources: (List<SourceRef>) -> Unit) {
    val src = sourcesFor(result, item)
    val desc = stringResource(R.string.a11y_source_link)
    // code_note = fixed text written by code (unreadable pages, notices, next steps): a plain system note, never styled as a finding
    val note = item.isCodeNote
    Surface(
        shape = MaterialTheme.shapes.small,
        color = if (note) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.surfaceVariant,
        border = if (note) androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant) else null,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(Spacing.m), verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
            Text(item.text, style = if (note) MaterialTheme.typography.bodyMedium else MaterialTheme.typography.titleSmall,
                color = if (note) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface)
            item.detail?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodyMedium) }
            if (src.isNotEmpty()) TextAction(stringResource(R.string.result_sources), { onSources(src) }, Modifier.semantics { contentDescription = desc })
        }
    }
}

// ---------------------------------------------------------------- chat

@Composable
fun ChatScreen(vm: ChatViewModel, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    ChatContent(s, onBack, vm::setDraft, vm::send)
}

@Composable
fun ChatContent(s: ChatUiState, onBack: () -> Unit, onDraft: (String) -> Unit, onSend: () -> Unit) {
    val send = stringResource(R.string.a11y_send_button)
    AppScaffold(
        stringResource(R.string.chat_title), onBack = onBack, offline = !s.online,
        bottomBar = {
            if (!s.online) Text(stringResource(R.string.chat_unavailable_offline), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            OutlinedTextField(s.draft, onDraft, modifier = Modifier.fillMaxWidth(), placeholder = { Text(stringResource(R.string.chat_hint)) }, enabled = s.online, minLines = 1, maxLines = 4)
            PrimaryButton(stringResource(R.string.chat_send), onSend, enabled = s.canSend, loading = s.sending, modifier = Modifier.semantics { contentDescription = send })
        },
    ) {
        if (s.messages.isEmpty()) EmptyState(stringResource(R.string.chat_empty))
        s.messages.forEach { m ->
            // Your messages sit on the right in a filled bubble; answers sit on the left in a bordered card.
            Box(Modifier.fillMaxWidth(), contentAlignment = if (m.fromUser) Alignment.CenterEnd else Alignment.CenterStart) {
                if (m.fromUser) {
                    val who = stringResource(R.string.chat_you)
                    Surface(
                        shape = MaterialTheme.shapes.medium, color = Rohini.colors.primaryContainer, contentColor = Rohini.colors.onPrimaryContainer,
                        modifier = Modifier.widthIn(max = 480.dp).semantics(mergeDescendants = true) { contentDescription = "$who: ${m.text}" },
                    ) {
                        Column(Modifier.padding(Spacing.m)) {
                            Text(who, style = MaterialTheme.typography.labelMedium)
                            Text(m.text)
                        }
                    }
                } else {
                    val who = stringResource(R.string.chat_answer)
                    RCard(Modifier.semantics(mergeDescendants = true) { contentDescription = "$who: ${m.text}" }) {
                        Text(who, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        if (m.refused) StatusChip(stringResource(R.string.chat_refused_note), ChipKind.Attention)
                        if (m.text.isNotBlank()) Text(m.text)
                    }
                }
            }
        }
        if (s.sending) Loading(label = stringResource(R.string.chat_thinking), modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        s.error?.let { ErrorBlock(it, null) }
    }
}

// ---------------------------------------------------------------- share

@Composable
fun ShareScreen(vm: ShareViewModel, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    var confirmRevoke by remember { mutableStateOf(false) }
    var copied by remember { mutableStateOf(false) }
    ShareContent(
        s, copied, onBack, vm::create,
        onSend = { url -> ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, url), null)) },
        onCopy = { url -> (ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("link", url)); copied = true },
        onRevoke = { confirmRevoke = true },
    )
    if (confirmRevoke) {
        AlertDialog(
            onDismissRequest = { confirmRevoke = false },
            text = { Text(stringResource(R.string.share_revoke_confirm)) },
            confirmButton = { TextButton(onClick = { confirmRevoke = false }) { Text(stringResource(R.string.btn_cancel)) } },
            dismissButton = { TextButton(onClick = { confirmRevoke = false; vm.revoke() }) { Text(stringResource(R.string.share_revoke), color = Rohini.colors.danger) } },
        )
    }
}

@Composable
fun ShareContent(s: ShareUiState, copied: Boolean, onBack: () -> Unit, onCreate: () -> Unit, onSend: (String) -> Unit, onCopy: (String) -> Unit, onRevoke: () -> Unit) {
    val share: ShareInfo? = s.share
    val large = isLargeText()
    AppScaffold(
        stringResource(R.string.share_title), onBack = onBack, offline = !s.online,
        bottomBar = {
            if (share == null) PrimaryButton(stringResource(R.string.share_create), onCreate, enabled = s.online, loading = s.busy)
            else {
                PrimaryButton(stringResource(R.string.share_send), { onSend(share.url) })
                if (!large) SecondaryButton(stringResource(if (copied) R.string.result_copied else R.string.share_copy), { onCopy(share.url) })
            }
        },
    ) {
        Text(stringResource(R.string.share_explain))
        s.error?.let { ErrorBlock(it, null) }
        if (share != null) {
            RCard {
                StatusChip(stringResource(R.string.share_active), ChipKind.Checked)
                SelectionContainer { Text(share.url, style = MaterialTheme.typography.bodyMedium) }
                if (share.expiresAt.isNotBlank()) Text(stringResource(R.string.share_expires, formatInstant(share.expiresAt)), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (large) SecondaryButton(stringResource(if (copied) R.string.result_copied else R.string.share_copy), { onCopy(share.url) })
            SecondaryButton(stringResource(R.string.share_revoke), onRevoke, enabled = !s.busy)
        }
    }
}
