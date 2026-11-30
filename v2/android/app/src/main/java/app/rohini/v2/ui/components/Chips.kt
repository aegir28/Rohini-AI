package app.rohini.v2.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing

/** What a status chip means. Every kind has its own icon shape AND words, so colour is never the only signal. */
enum class ChipKind { Neutral, Checked, Attention, Urgent, Progress, Waiting, NotNeeded, Failed }

@Composable
private fun Glyph(kind: ChipKind, tint: Color) {
    val size = 18.dp
    when (kind) {
        ChipKind.Checked -> Icon(Icons.Filled.Check, null, Modifier.size(size), tint = tint)
        ChipKind.Attention, ChipKind.Urgent -> Icon(Icons.Filled.Warning, null, Modifier.size(size), tint = tint)
        ChipKind.Progress -> Icon(Icons.Filled.Refresh, null, Modifier.size(size), tint = tint)
        ChipKind.Failed -> Icon(Icons.Filled.Close, null, Modifier.size(size), tint = tint)
        ChipKind.Neutral -> Icon(Icons.Filled.Info, null, Modifier.size(size), tint = tint)
        ChipKind.Waiting -> Canvas(Modifier.size(size)) { drawCircle(tint, radius = this.size.minDimension / 2 - 2.dp.toPx(), style = Stroke(2.dp.toPx())) }
        ChipKind.NotNeeded -> Canvas(Modifier.size(size)) {
            drawLine(tint, Offset(3.dp.toPx(), this.size.height / 2), Offset(this.size.width - 3.dp.toPx(), this.size.height / 2), 2.dp.toPx())
        }
    }
}

/** Status shown as icon + words (never colour only). Wraps at large text sizes. */
@Composable
fun StatusChip(text: String, kind: ChipKind = ChipKind.Neutral, modifier: Modifier = Modifier) {
    val c = Rohini.colors
    val (bg, fg, border) = when (kind) {
        ChipKind.Checked -> Triple(c.primaryContainer, c.onPrimaryContainer, c.primary)
        ChipKind.Attention -> Triple(c.cautionContainer, c.onCautionContainer, c.cautionStrong)
        ChipKind.Urgent -> Triple(c.urgentContainer, c.onUrgentContainer, c.urgentStrong)
        ChipKind.Failed -> Triple(c.cautionContainer, c.onCautionContainer, c.cautionStrong)
        ChipKind.Progress -> Triple(c.infoContainer, c.onInfoContainer, c.primary)
        ChipKind.Waiting, ChipKind.NotNeeded, ChipKind.Neutral -> Triple(c.surfaceVariant, c.onSurfaceVariant, c.outline)
    }
    Surface(shape = MaterialTheme.shapes.small, color = bg, contentColor = fg, border = BorderStroke(1.dp, border), modifier = modifier) {
        Row(
            Modifier.padding(horizontal = Spacing.s + 2.dp, vertical = Spacing.xs + 2.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically,
        ) {
            Glyph(kind, fg)
            Text(text, style = MaterialTheme.typography.labelMedium, color = fg)
        }
    }
}
