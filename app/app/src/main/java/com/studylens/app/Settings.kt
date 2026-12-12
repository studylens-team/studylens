package com.studylens.app

import android.content.Context

/** Backend address, student and frame source, saved on the phone. */
class Settings(context: Context) {
  private val prefs = context.getSharedPreferences("studylens", Context.MODE_PRIVATE)

  var baseUrl: String
    get() = prefs.getString(KEY_URL, DEFAULT_URL) ?: DEFAULT_URL
    set(value) = prefs.edit().putString(KEY_URL, normalizeUrl(value)).apply()

  var studentId: String
    get() = prefs.getString(KEY_STUDENT, DEFAULT_STUDENT) ?: DEFAULT_STUDENT
    set(value) = prefs.edit().putString(KEY_STUDENT, value.trim().ifEmpty { DEFAULT_STUDENT }).apply()

  /** Plays the tutor's voice as media, so the screen recorder captures it (for the demo video). */
  var recordingMode: Boolean
    get() = prefs.getBoolean(KEY_RECORDING, false)
    set(value) = prefs.edit().putBoolean(KEY_RECORDING, value).apply()

  companion object {
    private const val KEY_RECORDING = "recording_mode"
    private const val KEY_URL = "base_url"
    private const val KEY_STUDENT = "student_id"
    /** From app/local.properties (studylens.server_url, printed by scripts/start_demo.py); the
     *  address typed in the app's Settings wins once saved. */
    val DEFAULT_URL: String = BuildConfig.DEFAULT_SERVER_URL
    const val DEFAULT_STUDENT = "s1"

    /** "192.168.1.20:8000" or "http://192.168.1.20:8000/" both become "http://192.168.1.20:8000". */
    fun normalizeUrl(raw: String): String {
      var url = raw.trim().trimEnd('/')
      if (url.isEmpty()) return DEFAULT_URL
      if (!url.startsWith("http://") && !url.startsWith("https://")) url = "http://$url"
      return url
    }
  }
}
