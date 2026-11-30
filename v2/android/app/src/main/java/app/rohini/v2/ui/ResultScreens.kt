package app.rohini.v2.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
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
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import app.rohini.v2.R
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.data.api.Result
import app.rohini.v2.data.api.ResultItem
import app.rohini.v2.data.api.SourceRef
import app.rohini.v2.domain.SectionView
import app.rohini.v2.domain.sourcesFor
import app.rohini.v2.vm.ChatViewModel
import app.rohini.v2.vm.ResultViewModel
import app.rohini.v2.vm.ShareViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ResultScreen(
    vm: ResultViewModel, docNames: Map<String, String>,
    onBackToList: () -> Unit, onNotReady: () -> Unit, onRetried: () -> Unit,
    onChat: () -> Unit, onShare: (incomplete: Boolean) -> Unit, onDeleted: () -> Unit,
) {
    val s by vm.state.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    LaunchedEffect(s.deleted) { if (s.deleted) onDeleted() }
    LaunchedEffect(s.notReady) { if (s.notReady) onNotReady() }
    LaunchedEffect(s.retried) { if (s.retried) onRetried() }
    var sources by remember { mutableStateOf<List<SourceRef>?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    var confirmShare by remember { mutableStateOf(false) }
    var copied by remember { mutableStateOf(false) }
    val r = s.result

    AppScaffold(stringResource(R.string.result_title), onBack = onBackToList, offline = !s.online || s.fromCache) {
        if (s.loading) Loading()
        s.error?.let { ErrorBlock(it, if (s.notFound) null else vm::load) }
        if (s.fromCache) {
            Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.medium) {
                Column(Modifier.padding(12.dp)) {
                    Text(stringResource(R.string.result_cached_label, formatInstant(s.savedAt)), style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.result_cached_note), style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        if (r != null) {
            // urgent card is shown by the app-level overlay/pinned banner (UrgentBanner) above every screen of this case
            if (s.incomplete) {
                Surface(color = MaterialTheme.colorScheme.errorContainer, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(stringResource(R.string.result_incomplete_title), style = MaterialTheme.typography.titleSmall)
                        Text(stringResource(R.string.result_incomplete_body), style = MaterialTheme.typography.bodySmall)
                        PrimaryButton(stringResource(R.string.result_retry), vm::retry, enabled = s.online, loading = s.retrying)
                    }
                }
            }
            Text(stringResource(R.string.result_for_doctor), style = MaterialTheme.typography.titleSmall)
            if (s.allEmpty) Text(stringResource(R.string.section_empty))
            s.sections.forEach { sec -> SectionCard(sec, r, onSources = { sources = it }) }
            if (r.topQuestions.isNotEmpty()) {
                SectionTitle(stringResource(R.string.top_questions_title))
                r.topQuestions.forEach { q ->
                    Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp, modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(q.text, style = MaterialTheme.typography.titleSmall)
                            if (q.whyAsk.isNotBlank()) Text(stringResource(R.string.top_questions_why) + ": " + q.whyAsk, style = MaterialTheme.typography.bodySmall)
                            couldChangeRes(q.couldChange)?.let { Chip(stringResource(it)) }
                        }
                    }
                }
                SecondaryButton(stringResource(if (copied) R.string.result_copied else R.string.result_copy_questions), {
                    (ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("questions", s.questionsText))
                    copied = true
                })
            }
            // footer: screen note, disclaimer (server text), then actions
            if (r.screenNote.isNotBlank()) {
                SectionTitle(stringResource(R.string.result_screen_note_title))
                Text(r.screenNote, style = MaterialTheme.typography.bodySmall)
            }
            if (r.disclaimer.isNotBlank()) Text(r.disclaimer, style = MaterialTheme.typography.bodySmall)
            val shareDesc = stringResource(R.string.a11y_share_button)
            PrimaryButton(stringResource(R.string.share_title), { if (s.incomplete) confirmShare = true else onShare(false) }, enabled = s.online,
                modifier = Modifier.semantics { contentDescription = shareDesc })
            SecondaryButton(stringResource(R.string.chat_title), onChat, enabled = s.online)
            if (!s.online) Text(stringResource(R.string.chat_unavailable_offline), style = MaterialTheme.typography.bodySmall)
            val delDesc = stringResource(R.string.a11y_delete_button)
            SecondaryButton(stringResource(R.string.delete_case), { confirmDelete = true }, enabled = s.online, modifier = Modifier.semantics { contentDescription = delDesc })
        }
    }
    sources?.let { list ->
        ModalBottomSheet(onDismissRequest = { sources = null }) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                SectionTitle(stringResource(R.string.result_sources))
                list.forEach { src ->
                    Column {
                        Text(stringResource(R.string.result_source_page, docNames[src.documentId] ?: stringResource(R.string.source_unknown_file, src.documentId.take(8)), src.page ?: 1), style = MaterialTheme.typography.titleSmall)
                        Text(stringResource(R.string.result_source_quote, src.exactText))
                    }
                }
                SecondaryButton(stringResource(R.string.btn_close), { sources = null })
            }
        }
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
private fun SectionCard(sec: SectionView, result: Result, onSources: (List<SourceRef>) -> Unit) {
    var expanded by remember { mutableStateOf(false) }
    val title = sectionTitleRes(sec.id)?.let { stringResource(it) } ?: sec.serverTitle
    val expandDesc = stringResource(if (expanded) R.string.a11y_collapse else R.string.a11y_expand)
    Surface(shape = MaterialTheme.shapes.medium, tonalElevation = 2.dp, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SectionTitle(title)
            if (sec.summary.isNotBlank()) Text(sec.summary)
            if (sec.items.isNotEmpty()) {
                TextButton(
                    onClick = { expanded = !expanded },
                    modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = "$title, $expandDesc" },
                ) { Text(stringResource(if (expanded) R.string.result_hide_details else R.string.result_details)) }
                if (expanded) sec.items.forEach { item -> ItemRow(item, result, onSources) }
            }
        }
    }
}

@Composable
private fun ItemRow(item: ResultItem, result: Result, onSources: (List<SourceRef>) -> Unit) {
    val src = sourcesFor(result, item)
    val desc = stringResource(R.string.a11y_source_link)
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(item.text, style = MaterialTheme.typography.titleSmall)
        item.detail?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
        if (src.isNotEmpty()) TextButton(onClick = { onSources(src) }, modifier = Modifier.heightIn(min = 48.dp).semantics { contentDescription = desc }) {
            Text(stringResource(R.string.result_sources))
        }
    }
}

// ---------------------------------------------------------------- chat

@Composable
fun ChatScreen(vm: ChatViewModel, onBack: () -> Unit) {
    val s by vm.state.collectAsStateWithLifecycle()
    val send = stringResource(R.string.a11y_send_button)
    AppScaffold(
        stringResource(R.string.chat_title), onBack = onBack, offline = !s.online,
        bottomBar = {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (!s.online) Text(stringResource(R.string.chat_unavailable_offline), style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(s.draft, vm::setDraft, modifier = Modifier.fillMaxWidth(), placeholder = { Text(stringResource(R.string.chat_hint)) }, enabled = s.online)
                PrimaryButton(stringResource(R.string.chat_send), vm::send, enabled = s.canSend, loading = s.sending, modifier = Modifier.semantics { contentDescription = send })
            }
        },
    ) {
        if (s.messages.isEmpty()) Text(stringResource(R.string.chat_empty))
        s.messages.forEach { m ->
            Surface(
                shape = MaterialTheme.shapes.medium,
                color = if (m.fromUser) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    if (!m.fromUser && m.refused) Text(stringResource(R.string.chat_refused_note), style = MaterialTheme.typography.titleSmall)
                    if (m.text.isNotBlank()) Text(m.text)
                }
            }
        }
        if (s.sending) Text(stringResource(R.string.chat_thinking), modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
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
    AppScaffold(stringResource(R.string.share_title), onBack = onBack, offline = !s.online) {
        Text(stringResource(R.string.share_explain))
        s.error?.let { ErrorBlock(it, null) }
        val share = s.share
        if (share == null) {
            PrimaryButton(stringResource(R.string.share_create), vm::create, enabled = s.online, loading = s.busy)
        } else {
            Text(stringResource(R.string.share_active), style = MaterialTheme.typography.titleSmall)
            Text(share.url)
            if (share.expiresAt.isNotBlank()) Text(stringResource(R.string.share_expires, formatInstant(share.expiresAt)), style = MaterialTheme.typography.bodySmall)
            PrimaryButton(stringResource(R.string.share_send), {
                val i = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, share.url)
                ctx.startActivity(Intent.createChooser(i, null))
            })
            SecondaryButton(stringResource(if (copied) R.string.result_copied else R.string.share_copy), {
                (ctx.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("link", share.url)); copied = true
            })
            SecondaryButton(stringResource(R.string.share_revoke), { confirmRevoke = true }, enabled = !s.busy)
        }
    }
    if (confirmRevoke) {
        AlertDialog(
            onDismissRequest = { confirmRevoke = false },
            text = { Text(stringResource(R.string.share_revoke_confirm)) },
            confirmButton = { TextButton(onClick = { confirmRevoke = false; vm.revoke() }) { Text(stringResource(R.string.share_revoke)) } },
            dismissButton = { TextButton(onClick = { confirmRevoke = false }) { Text(stringResource(R.string.btn_cancel)) } },
        )
    }
}
