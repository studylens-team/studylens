import java.util.Properties

plugins {
  alias(libs.plugins.android.application)
  alias(libs.plugins.jetbrains.kotlin.android)
  alias(libs.plugins.compose.compiler)
}

android {
  namespace = "com.studylens.app"
  compileSdk = 35

  defaultConfig {
    applicationId = "com.studylens.app"
    minSdk = 31
    targetSdk = 34
    versionCode = 1
    versionName = "0.1"

    // Glasses (Meta Wearables toolkit): ids from the Wearables Developer Center, read from
    // glasses-android/local.properties (never committed). Left out, both are "0": Developer Mode, which works
    // once Developer Mode is on in the Meta AI app. See docs/GLASSES.md.
    val local = Properties().apply {
      val file = rootProject.file("local.properties")
      if (file.exists()) file.inputStream().use { load(it) }
    }
    manifestPlaceholders["mwdatApplicationId"] = local.getProperty("mwdat.application_id", "0")
    manifestPlaceholders["mwdatClientToken"] = local.getProperty("mwdat.client_token", "0")
    // The laptop's address for the app, also from local.properties: studylens.server_url, as
    // printed by scripts/start_demo.py. It can still be changed in the app's Settings.
    val serverUrl = local.getProperty("studylens.server_url", "http://192.168.1.10:8000").trim().replace("\"", "")
    buildConfigField("String", "DEFAULT_SERVER_URL", "\"$serverUrl\"")
  }

  buildTypes {
    release {
      isMinifyEnabled = false
      // Demo builds are signed with the debug key; no keystore in the repo.
      signingConfig = signingConfigs.getByName("debug")
    }
  }
  compileOptions {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
  }
  kotlinOptions { jvmTarget = "17" }
  buildFeatures {
    compose = true
    buildConfig = true
  }
}

dependencies {
  implementation(libs.androidx.core.ktx)
  implementation(libs.androidx.activity.compose)
  implementation(platform(libs.androidx.compose.bom))
  implementation(libs.androidx.ui)
  implementation(libs.androidx.material3)
  implementation(libs.androidx.lifecycle.runtime.compose)
  implementation(libs.androidx.lifecycle.viewmodel.compose)
  implementation(libs.camerax.core)
  implementation(libs.camerax.camera2)
  implementation(libs.camerax.lifecycle)
  implementation(libs.camerax.view)
  implementation(libs.okhttp)
  implementation(libs.mwdat.core)
  implementation(libs.mwdat.camera)
}
