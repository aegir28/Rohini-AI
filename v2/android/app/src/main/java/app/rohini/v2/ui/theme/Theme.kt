package app.rohini.v2.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.unit.dp

val LocalRohiniColors = staticCompositionLocalOf { LightRohiniColors }

/** Access the design tokens: `Rohini.colors.urgentStrong`. */
object Rohini {
    val colors: RohiniColors @Composable @ReadOnlyComposable get() = LocalRohiniColors.current
}

private fun RohiniColors.toScheme(): ColorScheme =
    if (isDark) darkColorScheme(
        primary = primary, onPrimary = onPrimary, primaryContainer = primaryContainer, onPrimaryContainer = onPrimaryContainer,
        secondary = primary, onSecondary = onPrimary, secondaryContainer = infoContainer, onSecondaryContainer = onInfoContainer,
        tertiaryContainer = infoContainer, onTertiaryContainer = onInfoContainer,
        background = background, onBackground = onBackground, surface = surface, onSurface = onSurface,
        surfaceVariant = surfaceVariant, onSurfaceVariant = onSurfaceVariant, outline = outline, outlineVariant = outline,
        error = danger, onError = onDanger, errorContainer = urgentContainer, onErrorContainer = onUrgentContainer,
        surfaceContainerHighest = surfaceVariant, surfaceContainerHigh = surfaceVariant, surfaceContainer = surface,
        surfaceContainerLow = surface, surfaceContainerLowest = surface,
    ) else lightColorScheme(
        primary = primary, onPrimary = onPrimary, primaryContainer = primaryContainer, onPrimaryContainer = onPrimaryContainer,
        secondary = primary, onSecondary = onPrimary, secondaryContainer = infoContainer, onSecondaryContainer = onInfoContainer,
        tertiaryContainer = infoContainer, onTertiaryContainer = onInfoContainer,
        background = background, onBackground = onBackground, surface = surface, onSurface = onSurface,
        surfaceVariant = surfaceVariant, onSurfaceVariant = onSurfaceVariant, outline = outline, outlineVariant = outline,
        error = danger, onError = onDanger, errorContainer = urgentContainer, onErrorContainer = onUrgentContainer,
        surfaceContainerHighest = surfaceVariant, surfaceContainerHigh = surfaceVariant, surfaceContainer = surface,
        surfaceContainerLow = surface, surfaceContainerLowest = surface,
    )

@Composable
fun RohiniTheme(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    val tokens = if (darkTheme) DarkRohiniColors else LightRohiniColors
    CompositionLocalProvider(LocalRohiniColors provides tokens) {
        MaterialTheme(
            colorScheme = tokens.toScheme(),
            typography = RohiniTypography,
            shapes = Shapes(small = RoundedCornerShape(8.dp), medium = RoundedCornerShape(14.dp), large = RoundedCornerShape(20.dp)),
            content = content,
        )
    }
}
