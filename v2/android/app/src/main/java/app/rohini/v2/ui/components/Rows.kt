@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package app.rohini.v2.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp
import app.rohini.v2.R
import app.rohini.v2.data.api.Fact
import app.rohini.v2.vm.FactRow
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing

/** One step of the reading/review list: label + status chip (icon and words). Read out as one item. */
@Composable
fun StepRow(label: String, statusLabel: String, kind: ChipKind, modifier: Modifier = Modifier) {
    val running = kind == ChipKind.Progress
    Surface(
        shape = MaterialTheme.shapes.small,
        color = if (running) MaterialTheme.colorScheme.surface else androidx.compose.ui.graphics.Color.Transparent,
        border = if (running) BorderStroke(1.dp, Rohini.colors.primary) else null,
        modifier = modifier.fillMaxWidth().semantics(mergeDescendants = true) { contentDescription = "$label, $statusLabel" },
    ) {
        val labelStyle = if (running) MaterialTheme.typography.titleSmall else MaterialTheme.typography.bodyMedium
        if (isLargeText()) Column(Modifier.padding(Spacing.s), verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
            Text(label, style = labelStyle)
            StatusChip(statusLabel, kind)
        } else Row(
            Modifier.padding(Spacing.s).heightIn(min = 40.dp),
            horizontalArrangement = Arrangement.spacedBy(Spacing.m), verticalAlignment = Alignment.CenterVertically,
        ) {
            StatusChip(statusLabel, kind)
            Text(label, Modifier.weight(1f), style = labelStyle)
        }
    }
}

/** Single- or multi-choice answer row. Whole row is the target (min 48dp), selected rows are tinted AND carry a check mark control. */
@Composable
fun ChoiceRow(label: String, selected: Boolean, multi: Boolean, onToggle: () -> Unit, modifier: Modifier = Modifier, contentDesc: String? = null) {
    val c = Rohini.colors
    Surface(
        shape = MaterialTheme.shapes.medium,
        color = if (selected) c.primaryContainer else MaterialTheme.colorScheme.surface,
        contentColor = if (selected) c.onPrimaryContainer else c.onSurface,
        border = BorderStroke(if (selected) 2.dp else 1.dp, if (selected) c.primary else c.outline),
        modifier = modifier.fillMaxWidth(),
    ) {
        Row(
            Modifier.heightIn(min = Spacing.target).toggleable(
                value = selected, role = if (multi) Role.Checkbox else Role.RadioButton, onValueChange = { onToggle() },
            ).semantics { if (contentDesc != null) contentDescription = contentDesc }.padding(horizontal = Spacing.m, vertical = Spacing.xs),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (multi) Checkbox(checked = selected, onCheckedChange = null) else RadioButton(selected = selected, onClick = null)
            Text(label, Modifier.padding(start = Spacing.m).weight(1f), style = MaterialTheme.typography.bodyMedium)
        }
    }
}

/** Where a point comes from: file, page and the exact written text. */
@Composable
fun SourceBlock(pageLine: String, quote: String, modifier: Modifier = Modifier) {
    Surface(shape = MaterialTheme.shapes.small, color = MaterialTheme.colorScheme.surfaceVariant, modifier = modifier.fillMaxWidth()) {
        Column(Modifier.padding(Spacing.m).semantics(mergeDescendants = true) {}, verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
            Text(pageLine, style = MaterialTheme.typography.titleSmall)
            Text(quote, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

/** A question the review asks: the question, then "Why we ask". Answers are placed below by the screen. */
@Composable
fun QuestionHeader(text: String, why: String, modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.s)) {
        Text(text, style = MaterialTheme.typography.titleMedium)
        if (why.isNotBlank()) {
            Surface(shape = MaterialTheme.shapes.small, color = MaterialTheme.colorScheme.surfaceVariant, modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(Spacing.m).semantics(mergeDescendants = true) {}) {
                    Text(stringResource(R.string.questions_why), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(why, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

/** Large-text layouts stack side-by-side buttons. */
@Composable
fun isLargeText(): Boolean = LocalDensity.current.fontScale >= 1.3f

/**
 * One fact read from the papers: name, value+unit, date, usual range, status chip (icon + words), the three decisions,
 * and "Show where this is written". Read as "name, value, unit, status" by TalkBack.
 */
@Composable
fun FactCard(
    row: FactRow, pageLine: String?, readOnly: Boolean,
    onConfirm: () -> Unit, onCorrect: () -> Unit, onReject: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val f: Fact = row.fact
    var showSource by remember { mutableStateOf(false) }
    val rejected = row.decision == "reject"
    val statusText = stringResource(
        when {
            rejected -> R.string.fact_reject
            f.status == "verified" -> R.string.fact_status_verified
            f.status == "user_reported" -> R.string.fact_status_user_reported
            else -> R.string.fact_status_uncertain
        },
    )
    val kind = when {
        rejected -> ChipKind.NotNeeded
        f.status == "verified" -> ChipKind.Checked
        f.status == "user_reported" -> ChipKind.Neutral
        else -> ChipKind.Attention
    }
    val readout = listOfNotNull(f.name, f.value, f.unit).joinToString(", ") + ", " + statusText
    RCard(modifier) {
        Column(Modifier.semantics(mergeDescendants = true) { contentDescription = readout }, verticalArrangement = Arrangement.spacedBy(Spacing.xs)) {
            Text(f.name, style = MaterialTheme.typography.titleMedium)
            Text(listOfNotNull(f.value, f.unit).joinToString(" "), style = MaterialTheme.typography.titleLarge)
            f.date?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            f.refRange?.let { Text(stringResource(R.string.fact_ref_range, it), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            StatusChip(statusText, kind, Modifier.padding(top = Spacing.xs))
        }
        row.error?.let { ErrorBlock(it, null) }
        if (row.pendingSync && row.error == null) Text(stringResource(R.string.fact_saved), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (!readOnly && !row.decided) {
            if (isLargeText()) {
                PrimaryButton(stringResource(R.string.fact_confirm), onConfirm)
                SecondaryButton(stringResource(R.string.fact_correct), onCorrect)
            } else Row(horizontalArrangement = Arrangement.spacedBy(Spacing.s)) {
                PrimaryButton(stringResource(R.string.fact_confirm), onConfirm, Modifier.weight(1f))
                SecondaryButton(stringResource(R.string.fact_correct), onCorrect, Modifier.weight(1f))
            }
            SecondaryButton(stringResource(R.string.fact_reject), onReject)
        } else if (!readOnly && row.pendingSync) {
            TextAction(stringResource(R.string.btn_retry), onConfirm)
        } else if (row.decided) {
            Text(stringResource(R.string.fact_saved), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
        f.source?.let { src ->
            val toggleDesc = stringResource(if (showSource) R.string.a11y_collapse else R.string.a11y_expand)
            TextAction(stringResource(R.string.fact_show_source), { showSource = !showSource }, Modifier.semantics { stateDescription = toggleDesc })
            if (showSource) SourceBlock(pageLine.orEmpty(), stringResource(R.string.result_source_quote, src.exactText))
        }
    }
}
