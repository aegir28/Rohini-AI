package app.rohini.v2.ui

import androidx.compose.runtime.Composable

/** Kept so existing callers (MainActivity, instrumented tests) keep working; the design system lives in ui.theme. */
@Composable
fun RohiniTheme(content: @Composable () -> Unit) = app.rohini.v2.ui.theme.RohiniTheme(content = content)
