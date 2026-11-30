package app.rohini.v2.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.rohini.v2.R
import app.rohini.v2.ui.theme.Rohini
import app.rohini.v2.ui.theme.Spacing

/**
 * A notice block: coloured container, icon, optional bold title, body, optional action. Kinds:
 *  Info (neutral): test data, offline, review running.   Caution (amber): incomplete, errors you can retry.
 * The icon + words carry the meaning; colour is only a hint.
 */
enum class NoticeKind { Info, Caution }

@Composable
fun NoticeBanner(
    kind: NoticeKind, text: String, modifier: Modifier = Modifier, title: String? = null,
    icon: ImageVector = if (kind == NoticeKind.Caution) Icons.Filled.Warning else Icons.Filled.Info,
    live: Boolean = false, action: @Composable (() -> Unit)? = null,
) {
    val c = Rohini.colors
    val (bg, fg, accent) = when (kind) {
        NoticeKind.Info -> Triple(c.infoContainer, c.onInfoContainer, c.primary)
        NoticeKind.Caution -> Triple(c.cautionContainer, c.onCautionContainer, c.cautionStrong)
    }
    Surface(
        shape = MaterialTheme.shapes.medium, color = bg, contentColor = fg,
        border = BorderStroke(1.dp, accent), modifier = modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(Spacing.m), horizontalArrangement = Arrangement.spacedBy(Spacing.m)) {
            Icon(icon, null, Modifier.size(24.dp), tint = if (kind == NoticeKind.Caution) fg else accent)
            Column(
                Modifier.weight(1f).let { if (live) it.semantics { liveRegion = LiveRegionMode.Polite } else it },
                verticalArrangement = Arrangement.spacedBy(Spacing.xs),
            ) {
                if (title != null) Text(title, style = MaterialTheme.typography.titleSmall)
                Text(text, style = MaterialTheme.typography.bodyMedium)
                action?.invoke()
            }
        }
    }
}

/** Thin full-width strip under the title: "Test data only". */
@Composable
fun TestDataBanner() {
    val c = Rohini.colors
    Surface(color = c.infoContainer, contentColor = c.onInfoContainer, modifier = Modifier.fillMaxWidth()) {
        Row(
            Modifier.padding(horizontal = Spacing.l, vertical = Spacing.s),
            horizontalArrangement = Arrangement.spacedBy(Spacing.s), verticalAlignment = Alignment.Top,
        ) {
            Icon(Icons.Filled.Info, null, Modifier.size(20.dp).padding(top = 2.dp), tint = c.primary)
            Text(stringResource(R.string.synthetic_banner), style = MaterialTheme.typography.labelMedium)
        }
    }
}

/** Offline strip. Calm wording from strings; not alarming. */
@Composable
fun OfflineBanner() {
    val c = Rohini.colors
    Surface(color = c.surfaceVariant, contentColor = c.onSurfaceVariant, modifier = Modifier.fillMaxWidth()) {
        Row(
            Modifier.padding(horizontal = Spacing.l, vertical = Spacing.s),
            horizontalArrangement = Arrangement.spacedBy(Spacing.s), verticalAlignment = Alignment.Top,
        ) {
            Icon(Icons.Filled.Info, null, Modifier.size(20.dp).padding(top = 2.dp), tint = c.onSurfaceVariant)
            Text(stringResource(R.string.state_offline_banner), style = MaterialTheme.typography.labelMedium)
        }
    }
}

/** "Review still running. This is not the final result." Always shown over early views; never styled as a result. */
@Composable
fun ReviewRunningBanner() {
    NoticeBanner(
        NoticeKind.Info, stringResource(R.string.review_running_note), title = stringResource(R.string.review_running_label),
        icon = androidx.compose.material.icons.Icons.Filled.Info,
    )
}

/** Shown on top of a result that is not complete. Amber, with the retry action; never a "ready" look. */
@Composable
fun IncompleteBanner(onRetry: (() -> Unit)?, retrying: Boolean, retryEnabled: Boolean) {
    NoticeBanner(
        NoticeKind.Caution, stringResource(R.string.result_incomplete_body), title = stringResource(R.string.result_incomplete_title),
        action = {
            if (onRetry != null) {
                androidx.compose.foundation.layout.Spacer(Modifier.height(Spacing.s))
                PrimaryButton(stringResource(R.string.result_retry), onRetry, enabled = retryEnabled, loading = retrying)
            }
        },
    )
}

/**
 * Full-width pinned banner shown above every later screen of an urgent case. Solid urgent colour with a warning
 * icon and words; the whole bar is one big tap target that reopens the full message. Static, no animation.
 */
@Composable
fun UrgentBanner(onClick: () -> Unit) {
    val c = Rohini.colors
    Surface(
        color = c.urgentStrong, contentColor = c.onUrgentStrong,
        modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.target).clickable(onClick = onClick).semantics { role = Role.Button },
    ) {
        Row(
            Modifier.statusBarsPadding().padding(horizontal = Spacing.l, vertical = Spacing.m),
            horizontalArrangement = Arrangement.spacedBy(Spacing.m), verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Filled.Warning, null, Modifier.size(24.dp))
            Text(stringResource(R.string.urgent_banner_short), style = MaterialTheme.typography.labelLarge)
        }
    }
}
