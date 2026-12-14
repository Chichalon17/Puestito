plugins {
    id("com.android.application")
    // START: FlutterFire Configuration
    id("com.google.gms.google-services")
    // END: FlutterFire Configuration
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "com.example.pos_waiter_app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    kotlinOptions {
        jvmTarget = JavaVersion.VERSION_11.toString()
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.example.pos_waiter_app"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    // Firma fija de El Puestito: la clave vive en los secretos de GitHub y el workflow
    // la deja en ANDROID_KEYSTORE_PATH. Sin ella (p. ej. compilando en una PC) se usa la de debug.
    val keystorePath = System.getenv("ANDROID_KEYSTORE_PATH")
    val keystorePass = System.getenv("ANDROID_KEYSTORE_PASSWORD")
    signingConfigs {
        if (!keystorePath.isNullOrEmpty() && !keystorePass.isNullOrEmpty()) {
            create("puestito") {
                storeFile = file(keystorePath)
                storePassword = keystorePass
                keyAlias = "puestito"
                keyPassword = keystorePass
            }
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.findByName("puestito") ?: signingConfigs.getByName("debug")
        }
    }
}

flutter {
    source = "../.."
}
