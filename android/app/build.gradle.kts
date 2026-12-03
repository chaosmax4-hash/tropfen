// Tropfen für Android: Java-Hülle (WebView) + Python 3.13 über Chaquopy.
// Der Tropfen-Kern (Ordner ../tropfen des Repositorys) wird beim Bauen hineinkopiert – EINE Quelle für PC und Handy.
plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

// (3.9) 32-Bit-Handys: gradle assembleRelease -Ptropfen32  → Python 3.11 (Chaquopy hat 32 Bit nur bis 3.11),
// armeabi-v7a/x86, eigener versionCode (−1). Ohne den Schalter bleibt alles wie bisher (64 Bit, Python 3.13).
val tropfen32 = project.hasProperty("tropfen32")

android {
    namespace = "de.tropfen.app"
    compileSdk = 37

    defaultConfig {
        applicationId = "de.tropfen.app"
        minSdk = 24
        targetSdk = 37
        versionCode = if (tropfen32) 3909 else 3910
        versionName = "3.9.1"
        ndk {
            // 64-Bit-Handys (arm64-v8a) und der Emulator (x86_64). Python 3.12+ gibt es nur für 64 Bit.
            abiFilters += if (tropfen32) listOf("armeabi-v7a", "x86") else listOf("arm64-v8a", "x86_64")
        }
    }

    // Fester Schlüssel, damit spätere Versionen sich über die alte installieren lassen.
    // Er liegt NICHT im öffentlichen Repository (keystore/ steht in .gitignore). Auf GitHub legt der
    // Workflow ihn aus dem Secret TROPFEN_KEYSTORE_B64 an. Fehlt er, wird mit dem Debug-Schlüssel signiert
    // (Test-APK – lässt sich nicht über eine offizielle Tropfen-Installation drüberinstallieren).
    val tropfenKeystore = rootProject.file("keystore/tropfen.jks")
    val tropfenSigned = tropfenKeystore.exists()
    if (!tropfenSigned) logger.warn("Tropfen: keystore/tropfen.jks fehlt – APK wird mit dem Debug-Schlüssel signiert.")

    signingConfigs {
        create("tropfen") {
            storeFile = tropfenKeystore
            storePassword = "tropfen-android"
            keyAlias = "tropfen"
            keyPassword = "tropfen-android"
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName(if (tropfenSigned) "tropfen" else "debug")
        }
        getByName("debug") {
            signingConfig = signingConfigs.getByName(if (tropfenSigned) "tropfen" else "debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    packaging {
        jniLibs { useLegacyPackaging = false }
    }

    // (3.9, Punkt 20/67) reproduzierbar + F-Droid: keine verschlüsselten Abhängigkeits-Metadaten im APK
    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }

    lint {
        // Lint soll den Build nicht abbrechen (z. B. Hinweis zu MANAGE_EXTERNAL_STORAGE, das hier gewollt ist).
        checkReleaseBuilds = false
        abortOnError = false
    }
}

// ---- Tropfen-Kern aus dem Repository übernehmen (../tropfen) ----
// Wird bei jedem Gradle-Lauf beim Konfigurieren frisch kopiert (keine Task-Abhängigkeiten nötig).
val tropfenSrc = rootProject.file("../tropfen")
val tropfenPy = layout.buildDirectory.dir("tropfen-py").get().asFile
if (!tropfenSrc.isDirectory) throw GradleException("Tropfen-Kern fehlt: $tropfenSrc (Repository vollständig?)")
File(tropfenPy, "tropfen").let { dst ->
    dst.deleteRecursively()
    tropfenSrc.walkTopDown()
        .filter { it.isFile && !it.path.contains("__pycache__") && !it.name.endsWith(".pyc") }
        .forEach { f -> f.copyTo(File(dst, f.relativeTo(tropfenSrc).path), overwrite = true) }
}

chaquopy {
    defaultConfig {
        version = if (tropfen32) "3.11" else "3.13"
        // Python 3.13 auf dem Bau-Rechner (für pip); sonst sucht Chaquopy selbst („py -3.13“ bzw. „python3.13“)
        System.getenv("TROPFEN_BUILD_PYTHON")?.let { buildPython(it) }
        pip {
            if (tropfen32) {                       // 32 Bit: was Chaquopy für Python 3.11 / armeabi-v7a anbietet
                install("numpy"); install("cryptography"); install("pynacl"); install("argon2-cffi")
            } else {
                install("numpy==1.26.2")
                install("cryptography==42.0.8")
                install("pynacl==1.5.0")
                install("argon2-cffi-bindings==21.2.0")
                install("argon2-cffi==23.1.0")
            }
        }
    }
    sourceSets {
        getByName("main") {
            srcDir(tropfenPy.absolutePath)
        }
    }
}

// (3.9, Punkt 20) Archive mit fester Reihenfolge und ohne Zeitstempel
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
