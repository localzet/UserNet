import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import java.util.Properties

plugins {
    id("com.android.application")
    id("dev.flutter.flutter-gradle-plugin")
}

val localProperties = Properties().apply {
    val localPropertiesFile = rootProject.file("local.properties")
    if (localPropertiesFile.exists()) {
        localPropertiesFile.inputStream().use { load(it) }
    }
}

val releaseStorePath = System.getenv("USERNET_KEYSTORE_FILE")
val releaseStoreFile = releaseStorePath?.let { file(it) } ?: file("keystore.jks")
val releaseStorePassword = System.getenv("USERNET_SIGNING_PASSWORD")
    ?: localProperties.getProperty("storePassword")
val releaseKeyAlias = System.getenv("USERNET_SIGNING_ALIAS")
    ?: localProperties.getProperty("keyAlias")
val releaseKeyPassword = System.getenv("USERNET_SIGNING_KEY_PASSWORD")
    ?: localProperties.getProperty("keyPassword")
    ?: releaseStorePassword
val releaseStoreType =
    System.getenv("USERNET_KEYSTORE_TYPE")
        ?: if (releaseStoreFile.extension.equals("p12", ignoreCase = true)) {
            "PKCS12"
        } else {
            "JKS"
        }
val hasReleaseSigning = releaseStoreFile.exists() &&
    releaseStorePassword != null &&
    releaseKeyAlias != null &&
    releaseKeyPassword != null &&
    releaseStoreType != null
val deferStableSigning = System.getenv("USERNET_SIGNING_DEFERRED") == "true"

android {
    namespace = "com.follow.clashx"
    compileSdk = libs.versions.compileSdk.get().toInt()
    ndkVersion = libs.versions.ndkVersion.get()

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
        isCoreLibraryDesugaringEnabled = true
    }

    defaultConfig {
        applicationId = "com.userlay.usernet"
        minSdk = flutter.minSdkVersion
        targetSdk = libs.versions.targetSdk.get().toInt()
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("release") {
                storeFile = releaseStoreFile
                storePassword = releaseStorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
                storeType = releaseStoreType
            }
        }
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }

    buildTypes {
        debug {
            isMinifyEnabled = false
            applicationIdSuffix = ".qa20261231"
        }

        release {
            isMinifyEnabled = true
            isShrinkResources = true
            if (deferStableSigning) {
                signingConfig = null
            } else if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            } else {
                signingConfig = signingConfigs.getByName("debug")
                applicationIdSuffix = ".dev"
            }

            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }

    sourceSets {
        // Unit tests live under android/tests/ instead of each module's src/test.
        getByName("test").java.setSrcDirs(listOf("../tests/app"))
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

flutter {
    source = "../.."
}

dependencies {
    implementation(project(":service"))
    implementation(project(":common"))
    implementation(project(":core"))
    implementation(libs.core.splashscreen)
    implementation(libs.gson)
    coreLibraryDesugaring(libs.desugar.jdk.libs)
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
}
