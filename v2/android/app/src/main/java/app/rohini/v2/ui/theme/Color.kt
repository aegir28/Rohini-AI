package app.rohini.v2.ui.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/**
 * Colour tokens. Calm teal and slate for everything normal; amber for "needs your attention / not final";
 * a deeper red only for the urgent-care state and destructive buttons. There is deliberately NO green
 * "all good" colour: nothing in this app may read as reassurance.
 * Every foreground/background pair is checked against WCAG AA in ContrastTest.
 */
@Immutable
data class RohiniColors(
    val isDark: Boolean,
    val background: Color, val onBackground: Color,
    val surface: Color, val onSurface: Color,
    val surfaceVariant: Color, val onSurfaceVariant: Color,
    val outline: Color,
    val primary: Color, val onPrimary: Color,
    val primaryContainer: Color, val onPrimaryContainer: Color,
    /** Neutral notices: test-data banner, offline, review still running. */
    val infoContainer: Color, val onInfoContainer: Color,
    /** Amber: incomplete, not final, unsure, errors you can retry. */
    val cautionContainer: Color, val onCautionContainer: Color, val cautionStrong: Color,
    /** Urgent care. Container for the text block; strong for border, banner and icon. */
    val urgentContainer: Color, val onUrgentContainer: Color, val urgentStrong: Color, val onUrgentStrong: Color,
    /** Destructive buttons (delete, sign out). Same hue family as urgent, never used for results. */
    val danger: Color, val onDanger: Color,
    val disabledContainer: Color, val onDisabled: Color,
)

val LightRohiniColors = RohiniColors(
    isDark = false,
    background = Color(0xFFF5F8F8), onBackground = Color(0xFF172326),
    surface = Color(0xFFFFFFFF), onSurface = Color(0xFF172326),
    surfaceVariant = Color(0xFFE4ECED), onSurfaceVariant = Color(0xFF384D51),
    outline = Color(0xFF5F777B),
    primary = Color(0xFF0B5C6B), onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Color(0xFFD3EAEE), onPrimaryContainer = Color(0xFF06363F),
    infoContainer = Color(0xFFE1E9F3), onInfoContainer = Color(0xFF1C3250),
    cautionContainer = Color(0xFFFFF0C9), onCautionContainer = Color(0xFF4A3400), cautionStrong = Color(0xFF8A5300),
    urgentContainer = Color(0xFFFCE6E3), onUrgentContainer = Color(0xFF5A0D08),
    urgentStrong = Color(0xFFA11F17), onUrgentStrong = Color(0xFFFFFFFF),
    danger = Color(0xFFA11F17), onDanger = Color(0xFFFFFFFF),
    disabledContainer = Color(0xFFDDE5E6), onDisabled = Color(0xFF4A5E62),
)

val DarkRohiniColors = RohiniColors(
    isDark = true,
    background = Color(0xFF0E1A1C), onBackground = Color(0xFFE1ECED),
    surface = Color(0xFF152427), onSurface = Color(0xFFE1ECED),
    surfaceVariant = Color(0xFF22363A), onSurfaceVariant = Color(0xFFBCCFD3),
    outline = Color(0xFF7C979C),
    primary = Color(0xFF86D3E0), onPrimary = Color(0xFF00323B),
    primaryContainer = Color(0xFF134F5B), onPrimaryContainer = Color(0xFFCBEEF4),
    infoContainer = Color(0xFF1F3045), onInfoContainer = Color(0xFFD5E3F5),
    cautionContainer = Color(0xFF45360A), onCautionContainer = Color(0xFFFFE9A8), cautionStrong = Color(0xFFE5A93B),
    urgentContainer = Color(0xFF55170F), onUrgentContainer = Color(0xFFFFDAD5),
    urgentStrong = Color(0xFFFFB4AA), onUrgentStrong = Color(0xFF4A0A05),
    danger = Color(0xFFFFB4AA), onDanger = Color(0xFF4A0A05),
    disabledContainer = Color(0xFF2A3C40), onDisabled = Color(0xFFA9BDC1),
)

/** WCAG 2.x contrast ratio between two opaque colours. */
fun contrastRatio(a: Color, b: Color): Double {
    fun ch(v: Float): Double {
        val x = v.toDouble()
        return if (x <= 0.03928) x / 12.92 else Math.pow((x + 0.055) / 1.055, 2.4)
    }
    fun lum(c: Color) = 0.2126 * ch(c.red) + 0.7152 * ch(c.green) + 0.0722 * ch(c.blue)
    val la = lum(a)
    val lb = lum(b)
    return (maxOf(la, lb) + 0.05) / (minOf(la, lb) + 0.05)
}

/** Text pairs (need 4.5:1) used by the design system. */
fun RohiniColors.textPairs(): List<Pair<String, Pair<Color, Color>>> = listOf(
    "onBackground/background" to (onBackground to background),
    "onSurface/surface" to (onSurface to surface),
    "onSurface/background" to (onSurface to background),
    "onSurfaceVariant/surfaceVariant" to (onSurfaceVariant to surfaceVariant),
    "onSurfaceVariant/surface" to (onSurfaceVariant to surface),
    "onSurfaceVariant/background" to (onSurfaceVariant to background),
    "onPrimary/primary" to (onPrimary to primary),
    "onPrimaryContainer/primaryContainer" to (onPrimaryContainer to primaryContainer),
    "primary/surface (text buttons)" to (primary to surface),
    "primary/background (text buttons)" to (primary to background),
    "onInfoContainer/infoContainer" to (onInfoContainer to infoContainer),
    "onCautionContainer/cautionContainer" to (onCautionContainer to cautionContainer),
    "onUrgentContainer/urgentContainer" to (onUrgentContainer to urgentContainer),
    "onUrgentStrong/urgentStrong" to (onUrgentStrong to urgentStrong),
    "onDanger/danger" to (onDanger to danger),
    "danger/surface (text buttons)" to (danger to surface),
    "onDisabled/disabledContainer" to (onDisabled to disabledContainer),
)

/** Non-text pairs (borders, icons, focus rings) need 3:1. */
fun RohiniColors.nonTextPairs(): List<Pair<String, Pair<Color, Color>>> = listOf(
    "outline/surface" to (outline to surface),
    "outline/background" to (outline to background),
    "primary/surface" to (primary to surface),
    "cautionStrong/cautionContainer" to (cautionStrong to cautionContainer),
    "urgentStrong/urgentContainer" to (urgentStrong to urgentContainer),
    "urgentStrong/background" to (urgentStrong to background),
)
