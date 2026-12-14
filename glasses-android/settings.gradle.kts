pluginManagement {
  repositories {
    google()
    mavenCentral()
    gradlePluginPortal()
  }
}

dependencyResolutionManagement {
  repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
  repositories {
    google()
    mavenCentral()
    // Glasses later: the Meta Wearables toolkit (mwdat) comes from GitHub Packages and needs
    // a token in local.properties. Add that repository when the glasses source is wired in.
  }
}

rootProject.name = "StudyLens"
include(":app")
