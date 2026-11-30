package app.rohini.v2

import app.rohini.v2.ui.theme.DarkRohiniColors
import app.rohini.v2.ui.theme.LightRohiniColors
import app.rohini.v2.ui.theme.contrastRatio
import app.rohini.v2.ui.theme.nonTextPairs
import app.rohini.v2.ui.theme.textPairs
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** WCAG AA for the design tokens: 4.5:1 for text pairs, 3:1 for borders and icons. */
class ContrastTest {
    private fun check(name: String, c: app.rohini.v2.ui.theme.RohiniColors) {
        val bad = mutableListOf<String>()
        c.textPairs().forEach { (n, p) -> val r = contrastRatio(p.first, p.second); if (r < 4.5) bad += "$name text $n = %.2f".format(r) }
        c.nonTextPairs().forEach { (n, p) -> val r = contrastRatio(p.first, p.second); if (r < 3.0) bad += "$name non-text $n = %.2f".format(r) }
        assertTrue(bad.joinToString("\n"), bad.isEmpty())
    }

    @Test fun lightTokensMeetAA() = check("light", LightRohiniColors)
    @Test fun darkTokensMeetAA() = check("dark", DarkRohiniColors)

    @Test fun ratioMathIsRight() {
        assertEquals(21.0, contrastRatio(androidx.compose.ui.graphics.Color.Black, androidx.compose.ui.graphics.Color.White), 0.01)
        assertEquals(1.0, contrastRatio(androidx.compose.ui.graphics.Color.White, androidx.compose.ui.graphics.Color.White), 0.001)
    }

    @Test fun urgentIsNotGreenAndDiffersFromCaution() {
        // urgent must not be confusable with the amber "not final" state or with any calm colour
        assertTrue(LightRohiniColors.urgentStrong != LightRohiniColors.cautionStrong)
        assertTrue(LightRohiniColors.urgentContainer != LightRohiniColors.cautionContainer)
        assertTrue(LightRohiniColors.urgentStrong.red > LightRohiniColors.urgentStrong.green * 3)
    }
}
