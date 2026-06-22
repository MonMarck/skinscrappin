import androidx.compose.desktop.ui.tooling.preview.Preview
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import java.io.File

@Composable
@Preview
fun App() {
    SkinmakerTheme {
        var statusText by remember { mutableStateOf("Prêt. En attente du Superviseur...") }

        Column(
            modifier = Modifier.fillMaxSize().padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            Text(text = "Skinmaker Premium Client", style = SkinmakerTypography.bodyLarge)
            Spacer(modifier = Modifier.height(16.dp))
            
            Button(onClick = {
                statusText = "Requête vers l'Agent Superviseur..."
                
                // --- Mock du workflow A2A ---
                // Le client demande à l'Agent Superviseur, qui demande à l'Agent Ingénieur
                val mockBmap = File.createTempFile("texture", ".bmap").apply { 
                    writeBytes(ByteArray(1024)) // 1024 est % 4 == 0
                }
                val mockVeli = File.createTempFile("config", ".veli").apply { 
                    writeText("VELI_META_DATA") 
                }
                
                // Injection locale
                val success = IoService.injectFiles(mockBmap, mockVeli)
                statusText = if (success) "Succès : Fichiers injectés dans Wreckfest 2 !" else "Échec I/O."
                
                mockBmap.deleteOnExit()
                mockVeli.deleteOnExit()
            }) {
                Text("Générer & Injecter")
            }
            
            Spacer(modifier = Modifier.height(16.dp))
            Text(statusText, color = md_theme_light_primary)
        }
    }
}

fun main() = application {
    Window(onCloseRequest = ::exitApplication, title = "Skinmaker") {
        App()
    }
}
