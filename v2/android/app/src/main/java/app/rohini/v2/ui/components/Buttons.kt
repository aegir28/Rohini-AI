package app.rohini.v2.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import app.rohini.v2.R
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing

/** One main action per screen. 56dp minimum, grows with text, label wraps. */
@Composable
fun PrimaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, loading: Boolean = false) {
    val c = Rohini.colors
    val loadingLabel = stringResource(R.string.a11y_loading)
    Button(
        onClick = onClick, enabled = enabled && !loading,
        modifier = modifier.fillMaxWidth().heightIn(min = Spacing.primaryButton),
        shape = MaterialTheme.shapes.medium,
        colors = ButtonDefaults.buttonColors(
            containerColor = c.primary, contentColor = c.onPrimary,
            disabledContainerColor = c.disabledContainer, disabledContentColor = c.onDisabled,
        ),
        contentPadding = PaddingValues(horizontal = Spacing.l, vertical = Spacing.m),
    ) {
        if (loading) androidx.compose.foundation.layout.Row(horizontalArrangement = Arrangement.spacedBy(Spacing.s), verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
            CircularProgressIndicator(Modifier.size(22.dp).semantics { contentDescription = loadingLabel }, strokeWidth = 2.dp, color = c.onDisabled)
            Text(text, textAlign = TextAlign.Center)
        } else Text(text, textAlign = TextAlign.Center)
    }
}

@Composable
fun SecondaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    val c = Rohini.colors
    OutlinedButton(
        onClick = onClick, enabled = enabled,
        modifier = modifier.fillMaxWidth().heightIn(min = Spacing.target),
        shape = MaterialTheme.shapes.medium,
        border = BorderStroke(1.5.dp, if (enabled) c.primary else c.outline.copy(alpha = 0.5f)),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = c.primary, disabledContentColor = c.onDisabled),
        contentPadding = PaddingValues(horizontal = Spacing.l, vertical = Spacing.s),
    ) { Text(text, textAlign = TextAlign.Center) }
}

/** Destructive action (delete, sign out). Never the default button of a dialog. */
@Composable
fun DangerButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val c = Rohini.colors
    Button(
        onClick = onClick, modifier = modifier.fillMaxWidth().heightIn(min = Spacing.target),
        shape = MaterialTheme.shapes.medium,
        colors = ButtonDefaults.buttonColors(containerColor = c.danger, contentColor = c.onDanger),
    ) { Text(text, textAlign = TextAlign.Center) }
}

/** Low-emphasis action inside a card (show details, remove, retry). 48dp tall. */
@Composable
fun TextAction(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, destructive: Boolean = false, quiet: Boolean = false) {
    val c = Rohini.colors
    TextButton(
        onClick = onClick, enabled = enabled, modifier = modifier.heightIn(min = Spacing.target),
        colors = ButtonDefaults.textButtonColors(contentColor = if (quiet) c.onSurfaceVariant else if (destructive) c.danger else c.primary, disabledContentColor = c.onDisabled),
    ) { Text(text, style = MaterialTheme.typography.labelLarge) }
}

@Composable
@Suppress("unused")
private fun fill() = Modifier.fillMaxWidth()
