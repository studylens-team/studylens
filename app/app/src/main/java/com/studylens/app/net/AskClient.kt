package com.studylens.app.net

import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

/** The reply from POST /ask, as contracts/ask.json describes it. */
data class AskReply(
  val transcript: String,
  val replyText: String,
  val replyAudioUrl: String?,
  val concept: String?,
  val mistake: String?,
  val step: String?,
  val memoryUpdated: Boolean,
  val error: String?,
)

/** Talks to the backend on the laptop. */
class AskClient(private val baseUrl: String) {
  private val http = OkHttpClient.Builder()
    .connectTimeout(5, TimeUnit.SECONDS)
    // The backend gives each tool about 8 s; vision, Codex and TTS can run one after another.
    .readTimeout(40, TimeUnit.SECONDS)
    .writeTimeout(20, TimeUnit.SECONDS)
    .build()

  /** True when the backend runs with mocks (USE_MOCKS=1). */
  suspend fun healthMocks(): Boolean = withContext(Dispatchers.IO) {
    val request = Request.Builder().url(url("/health")).get().build()
    http.newCall(request).execute().use { res ->
      if (!res.isSuccessful) throw IOException("Backend answered ${res.code}")
      JSONObject(res.body!!.string()).optBoolean("mocks", false)
    }
  }

  suspend fun ask(photo: ByteArray, audio: ByteArray, studentId: String, sessionId: String, mode: String): AskReply =
    withContext(Dispatchers.IO) {
      val body = MultipartBody.Builder()
        .setType(MultipartBody.FORM)
        .addFormDataPart("photo", "page.jpg", photo.toRequestBody(JPEG))
        .addFormDataPart("audio", "question.m4a", audio.toRequestBody(M4A))
        .addFormDataPart("student_id", studentId)
        .addFormDataPart("session_id", sessionId)
        .addFormDataPart("mode", mode)
        .build()
      val request = Request.Builder().url(url("/ask")).post(body).build()
      http.newCall(request).execute().use { res ->
        if (!res.isSuccessful) throw IOException("Backend answered ${res.code}")
        parse(JSONObject(res.body!!.string()))
      }
    }

  private fun parse(json: JSONObject): AskReply {
    val detected = json.optJSONObject("detected") ?: JSONObject()
    return AskReply(
      transcript = json.optString("transcript", ""),
      replyText = json.optString("reply_text", ""),
      replyAudioUrl = json.nullableString("reply_audio_url")?.let { absolute(it) },
      concept = detected.nullableString("concept"),
      mistake = detected.nullableString("mistake"),
      step = detected.nullableString("step"),
      memoryUpdated = json.optBoolean("memory_updated", false),
      error = json.nullableString("error"),
    )
  }

  private fun url(path: String) = (baseUrl.trimEnd('/') + path).toHttpUrl()

  /** reply_audio_url is usually a path like /audio/x.mp3 on the same backend. */
  private fun absolute(pathOrUrl: String): String =
    if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) pathOrUrl
    else baseUrl.trimEnd('/') + "/" + pathOrUrl.trimStart('/')

  private fun JSONObject.nullableString(key: String): String? =
    if (!has(key) || isNull(key)) null else getString(key).ifBlank { null }

  companion object {
    private val JPEG = "image/jpeg".toMediaType()
    private val M4A = "audio/m4a".toMediaType()
  }
}
