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
    // The Meta Wearables toolkit (mwdat, for the glasses) is on Maven Central: no extra repository.
  }
}

rootProject.name = "StudyLens"
include(":app")
