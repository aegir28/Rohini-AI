package app.rohini.v2.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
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
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.ui.graphics.Color
import app.rohini.v2.R
import app.rohini.v2.data.api.AppError
import app.rohini.v2.data.api.ErrorCode
import app.rohini.v2.domain.Limits
import kotlinx.coroutines.delay

/** Plain, high-contrast Material 3 theme. Body text 18sp with 1.4x line height (Devanagari needs the room). UI pass comes later. */
@Composable
fun RohiniTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    val colors = if (dark) darkColorScheme() else lightColorScheme(
        primary = Color(0xFF0B5C6B), onPrimary = Color.White, error = Color(0xFFB3261E),
    )
    fun t(size: Int) = TextStyle(fontSize = size.sp, lineHeight = (size * 1.4f).sp)
    val typo = Typography(
        bodyLarge = t(18), bodyMedium = t(18), bodySmall = t(16),
        titleLarge = t(24), titleMedium = t(20), titleSmall = t(18),
        labelLarge = t(18), labelMedium = t(16), labelSmall = t(14),
        headlineSmall = t(26),
    )
    MaterialTheme(colorScheme = colors, typography = typo, content = content)
}

/**
 * Standard screen frame: title bar with back, always-visible "Test data only" banner, optional offline banner,
 * scrolling column body.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppScaffold(
    title: String,
    onBack: (() -> Unit)? = null,
    offline: Boolean = false,
    scroll: Boolean = true,
    bottomBar: @Composable (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Scaffold(
        topBar = {
            Column {
                TopAppBar(
                    title = { Text(title, modifier = Modifier.semantics { heading() }) },
                    navigationIcon = {
                        if (onBack != null) IconButton(onClick = onBack, modifier = Modifier.size(48.dp)) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = stringResource(R.string.a11y_back))
                        }
                    },
                )
                Banner(stringResource(R.string.synthetic_banner), MaterialTheme.colorScheme.tertiaryContainer, MaterialTheme.colorScheme.onTertiaryContainer)
                if (offline) Banner(stringResource(R.string.state_offline_banner), MaterialTheme.colorScheme.secondaryContainer, MaterialTheme.colorScheme.onSecondaryContainer)
            }
        },
        bottomBar = { bottomBar?.invoke() },
    ) { pad ->
        val mod = Modifier.fillMaxSize().padding(pad).let { if (scroll) it.verticalScroll(rememberScrollState()) else it }.padding(16.dp)
        Column(modifier = mod, verticalArrangement = Arrangement.spacedBy(12.dp), content = content)
    }
}

@Composable
fun Banner(text: String, bg: Color, fg: Color, modifier: Modifier = Modifier) {
    Surface(color = bg, contentColor = fg, modifier = modifier.fillMaxWidth()) {
        Text(text, modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp), style = MaterialTheme.typography.labelMedium)
    }
}

@Composable
fun PrimaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, loading: Boolean = false) {
    Button(
        onClick = onClick, enabled = enabled && !loading,
        modifier = modifier.fillMaxWidth().heightIn(min = 56.dp),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
    ) {
        if (loading) CircularProgressIndicator(Modifier.size(24.dp).semantics { contentDescription = "" }, strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
        else Text(text)
    }
}

@Composable
fun SecondaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    OutlinedButton(onClick = onClick, enabled = enabled, modifier = modifier.fillMaxWidth().heightIn(min = 48.dp)) { Text(text) }
}

@Composable
fun DangerButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Button(
        onClick = onClick, modifier = modifier.fillMaxWidth().heightIn(min = 48.dp),
        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error, contentColor = MaterialTheme.colorScheme.onError),
    ) { Text(text) }
}

@Composable
fun Loading(modifier: Modifier = Modifier) {
    val label = stringResource(R.string.a11y_loading)
    Box(modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
        CircularProgressIndicator(Modifier.semantics { contentDescription = label })
    }
}

/** Status shown as words (never colour only). */
@Composable
fun Chip(text: String, modifier: Modifier = Modifier) {
    Surface(shape = MaterialTheme.shapes.small, color = MaterialTheme.colorScheme.secondaryContainer, modifier = modifier) {
        Text(text, modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp), style = MaterialTheme.typography.labelMedium)
    }
}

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

/** One sentence plus one clear action. For rate limits the button waits for the countdown. */
@Composable
fun ErrorBlock(error: AppError, onRetry: (() -> Unit)?, modifier: Modifier = Modifier, retryLabel: String = stringResource(R.string.btn_retry)) {
    var remaining by remember(error) { mutableIntStateOf(if (error.code == ErrorCode.RATE_LIMITED) (error.retryAfterS ?: 30) else 0) }
    LaunchedEffect(error) { while (remaining > 0) { delay(1000); remaining-- } }
    val shown = if (error.code == ErrorCode.RATE_LIMITED) AppError(error.code, error.http, remaining) else error
    Surface(color = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer, shape = MaterialTheme.shapes.medium, modifier = modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(errorText(shown), modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            if (onRetry != null) SecondaryButton(retryLabel, onRetry, enabled = remaining == 0)
        }
    }
}

@Composable
fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
}

@Composable
fun SmallGap() = Spacer(Modifier.height(4.dp))

@Composable
fun RowSpaced(content: @Composable () -> Unit) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) { content() }
}

fun formatInstant(iso: String?): String = try {
    java.time.format.DateTimeFormatter.ofLocalizedDateTime(java.time.format.FormatStyle.MEDIUM)
        .withZone(java.time.ZoneId.systemDefault()).withLocale(java.util.Locale.getDefault())
        .format(java.time.Instant.parse(iso))
} catch (e: Exception) { iso.orEmpty() }
