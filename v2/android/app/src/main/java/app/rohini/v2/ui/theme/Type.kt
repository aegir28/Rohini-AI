package app.rohini.v2.ui.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * All sizes are sp, so they follow the phone's font size up to 200%. Body is 18sp. Line height is about 1.45x:
 * Devanagari needs the room for matras above and below the line. No text uses a fixed-height box.
 */
private fun style(size: Int, weight: FontWeight = FontWeight.Normal, ratio: Float = 1.45f): TextStyle =
    TextStyle(fontSize = size.sp, lineHeight = (size * ratio).sp, fontWeight = weight)

val RohiniTypography = Typography(
    headlineMedium = style(30, FontWeight.Bold, 1.3f),
    headlineSmall = style(26, FontWeight.Bold, 1.35f),
    titleLarge = style(24, FontWeight.Bold, 1.35f),
    titleMedium = style(20, FontWeight.SemiBold, 1.4f),
    titleSmall = style(18, FontWeight.SemiBold),
    bodyLarge = style(18),
    bodyMedium = style(18),
    bodySmall = style(16),
    labelLarge = style(18, FontWeight.SemiBold),
    labelMedium = style(16, FontWeight.Medium),
    labelSmall = style(14, FontWeight.Medium),
)

object Spacing {
    val xs = 4.dp
    val s = 8.dp
    val m = 12.dp
    val l = 16.dp
    val xl = 24.dp

    /** Minimum touch target (Android guideline). */
    val target = 48.dp
    val primaryButton = 56.dp
}
