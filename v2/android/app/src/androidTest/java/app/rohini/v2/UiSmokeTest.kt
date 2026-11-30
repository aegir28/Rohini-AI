package app.rohini.v2

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import app.rohini.v2.data.api.Urgent
import app.rohini.v2.domain.UrgentEntry
import app.rohini.v2.ui.ConsentScreen
import app.rohini.v2.ui.RohiniTheme
import app.rohini.v2.ui.UrgentScreen
import org.junit.Rule
import org.junit.Test

/**
 * Compose UI smoke tests. NOT RUN in this wave: they need an emulator or device, which was not available.
 * Run with: ./gradlew connectedDebugAndroidTest
 */
class UiSmokeTest {
    @get:Rule val rule = createComposeRule()

    @Test fun urgentScreen_showsServerTextAndCallButton() {
        val entry = UrgentEntry("c1", "Please get help now (server text)", "r1", false)
        var continued = false
        rule.setContent { RohiniTheme { UrgentScreen(entry) { continued = true } } }
        rule.onNodeWithText("Please get help now (server text)").assertIsDisplayed()
        rule.onNodeWithText("Call 112").assertIsDisplayed()
        rule.onNodeWithText("I have read this - continue to my papers").performClick()
        assert(continued)
    }
}
