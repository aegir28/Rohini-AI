package app.rohini.v2.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.rohini.v2.R
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.domain.Limits
import app.rohini.v2.ui.theme.Spacing
import kotlinx.coroutines.delay

@Composable
fun errorText(e: AppError): String = when (e.code) {
    ErrorCode.UNAUTHORIZED -> stringResource(R.string.err_unauthorized)
    ErrorCode.FORBIDDEN_NOT_FOUND -> stringResource(R.string.err_forbidden_not_found)
    ErrorCode.FILE_TOO_LARGE -> stringResource(R.string.err_file_too_large, (Limits.MAX_FILE_BYTES / (1024 * 1024)).toInt())
    ErrorCode.TOO_MANY_FILES -> stringResource(R.string.err_too_many_files, Limits.MAX_FILES)
    ErrorCode.UNSUPPORTED_TYPE -> stringResource(R.string.err_unsupported_type)
    ErrorCode.UNSAFE_FILE -> stringResource(R.string.err_unsafe_file)
    ErrorCode.NOT_SYNTHETIC -> stringResource(R.string.err_not_synthetic)
    ErrorCode.BUDGET_EXHAUSTED -> stringResource(R.string.err_budget_exhausted)
    ErrorCode.RATE_LIMITED -> stringResource(R.string.err_rate_limited, e.retryAfterS ?: 30)
    ErrorCode.CASE_NOT_READY -> stringResource(R.string.err_case_not_ready)
    ErrorCode.RUN_FAILED -> stringResource(R.string.err_run_failed)
    ErrorCode.VALIDATION -> stringResource(R.string.err_validation)
    ErrorCode.NO_NETWORK -> stringResource(R.string.err_no_network)
    ErrorCode.TIMEOUT -> stringResource(R.string.err_timeout)
    ErrorCode.UNKNOWN -> stringResource(R.string.err_unknown)
}

@Composable
fun errorTextFor(code: ErrorCode): String = errorText(AppError(code))

/** One sentence plus one clear action. For rate limits the button waits for the countdown. Amber, never red. */
@Composable
fun ErrorBlock(error: AppError, onRetry: (() -> Unit)?, modifier: Modifier = Modifier, retryLabel: String = stringResource(R.string.btn_retry)) {
    var remaining by remember(error) { mutableIntStateOf(if (error.code == ErrorCode.RATE_LIMITED) (error.retryAfterS ?: 30) else 0) }
    LaunchedEffect(error) { while (remaining > 0) { delay(1000); remaining-- } }
    val shown = if (error.code == ErrorCode.RATE_LIMITED) AppError(error.code, error.http, remaining) else error
    NoticeBanner(
        NoticeKind.Caution, errorText(shown), modifier = modifier, live = true,
        action = { if (onRetry != null) SecondaryButton(retryLabel, onRetry, enabled = remaining == 0) },
    )
}

/** Spinner with a spoken label. Pass [label] to also show words (the loading state is never only a spinner). */
@Composable
fun Loading(modifier: Modifier = Modifier, label: String? = stringResource(R.string.loading)) {
    val spoken = stringResource(R.string.a11y_loading)
    Row(
        modifier.fillMaxWidth().padding(Spacing.xl).semantics(mergeDescendants = true) { contentDescription = spoken },
        horizontalArrangement = Arrangement.spacedBy(Spacing.m, Alignment.CenterHorizontally), verticalAlignment = Alignment.CenterVertically,
    ) {
        CircularProgressIndicator(Modifier.size(28.dp), strokeWidth = 3.dp)
        if (label != null) Text(label, style = MaterialTheme.typography.bodyMedium)
    }
}

/** Empty list or section: a short title, one calming sentence, optional single action. */
@Composable
fun EmptyState(title: String, body: String? = null, modifier: Modifier = Modifier, action: @Composable (() -> Unit)? = null) {
    RCard(modifier) {
        Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        if (body != null) Text(body, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        action?.invoke()
    }
}
