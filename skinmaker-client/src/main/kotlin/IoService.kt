import java.io.File
import java.nio.file.Files
import java.nio.file.Paths
import java.nio.file.StandardCopyOption

object IoService {
    // Chemin cible spécifique à Wreckfest 2
    private val TARGET_DIR = "C:\\Wreckfest 2\\mods\\Skinmaker_Premium\\data\\vehicle\\car01\\part\\livery\\"

    /**
     * Vérification Mathématique stricte Modulo 4
     * Garantit que la largeur et la hauteur de l'image brute sont divisibles par 4
     * (W ≡ 0 (mod 4) et H ≡ 0 (mod 4)) pour empêcher le moteur ROMU de planter avant la conversion.
     */
    fun checkModulo4(width: Int, height: Int): Boolean {
        return (width % 4 == 0) && (height % 4 == 0)
    }

    /**
     * Injection silencieuse en arrière-plan
     */
    fun injectFiles(bmapFile: File, veliFile: File): Boolean {
        try {
            val targetPath = Paths.get(TARGET_DIR)
            if (!Files.exists(targetPath)) {
                Files.createDirectories(targetPath)
            }

            // Simulation de la lecture des dimensions de l'image brute
            val simulatedWidth = 2048
            val simulatedHeight = 1024

            if (!checkModulo4(simulatedWidth, simulatedHeight)) {
                println("Avertissement: Les dimensions (W:$simulatedWidth, H:$simulatedHeight) ne sont pas des multiples de 4 ! Risque de plantage du moteur ROMU.")
            }

            Files.copy(
                bmapFile.toPath(),
                Paths.get(TARGET_DIR, bmapFile.name),
                StandardCopyOption.REPLACE_EXISTING
            )
            
            Files.copy(
                veliFile.toPath(),
                Paths.get(TARGET_DIR, veliFile.name),
                StandardCopyOption.REPLACE_EXISTING
            )
            
            println("Injection réussie vers $TARGET_DIR")
            return true
        } catch (e: Exception) {
            println("Échec I/O : ${e.message}")
            return false
        }
    }
}
