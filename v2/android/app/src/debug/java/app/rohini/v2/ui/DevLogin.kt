package app.rohini.v2.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import app.rohini.v2.ui.components.SecondaryButton

/** DEBUG BUILDS ONLY: paste a dev token for the local test backend. The release source set has an empty version. */
@Composable
fun DevLoginSection(onToken: (String) -> Unit) {
    var token by remember { mutableStateOf("") }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Dev login (debug build only)")
        OutlinedTextField(token, { token = it }, label = { Text("Dev token") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
        SecondaryButton("Use dev token", { onToken(token) }, enabled = token.isNotBlank())
    }
}
