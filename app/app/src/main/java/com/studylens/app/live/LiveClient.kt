package com.studylens.app.live

import android.util.Base64
import java.util.concurrent.TimeUnit
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject

/** What the server sends during a live session (contracts/live.json, server_to_client). */
interface LiveListener {
  fun onReady(mocks: Boolean)
  fun onSpeechStarted()
  fun onTranscript(text: String)
  fun onDetected(concept: String?, mistake: String?, step: String?)
  fun onAudio(pcm: ByteArray)
  fun onReplyText(text: String)
  /** The tutor can't read the page from the live frames: ask the student for a sharp photo. */
  fun onPhotoRequest(text: String)
  /** A short line to show on screen for a few seconds (contracts/live_captions.json), e.g. "Hint 1 of 3". */
  fun onCaption(text: String) {}
  fun onError(message: String)
  fun onClosed()
}

/**
 * DRAFT for Adam's side to take over. One WebSocket to `/live` on the laptop: sends mic audio
 * (PCM 16-bit, 24 kHz, mono) and camera frames (JPEG), receives the tutor's voice and text.
 * Not built yet (no Android SDK where it was written).
 */
class LiveClient(baseUrl: String, studentId: String, sessionId: String, private val listener: LiveListener) {
  private val http = OkHttpClient.Builder().readTimeout(0, TimeUnit.MILLISECONDS).build()
  private val url = baseUrl.toHttpUrl().newBuilder()
    .addPathSegment("live")
    .addQueryParameter("student_id", studentId)
    .addQueryParameter("session_id", sessionId)
    .build()
  private var socket: WebSocket? = null

  fun connect() {
    // OkHttp takes http(s) URLs for WebSockets and upgrades them itself.
    socket = http.newWebSocket(Request.Builder().url(url).build(), object : WebSocketListener() {
      override fun onMessage(webSocket: WebSocket, text: String) = handle(text)

      override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
        listener.onError("Connexion Live perdue.")
        listener.onClosed()
      }

      override fun onClosed(webSocket: WebSocket, code: Int, reason: String) = listener.onClosed()
    })
  }

  fun sendAudio(pcm: ByteArray) = send("audio", pcm)

  fun sendFrame(jpeg: ByteArray) = send("frame", jpeg)

  /** One full-resolution photo of the page, after photo_request or any time (under 8 MB). */
  fun sendPhoto(jpeg: ByteArray) = send("photo", jpeg)

  fun commit() {
    socket?.send(JSONObject().put("type", "commit").toString())
  }

  fun close() {
    socket?.close(1000, "live off")
    socket = null
  }

  private fun send(type: String, bytes: ByteArray) {
    val data = Base64.encodeToString(bytes, Base64.NO_WRAP)
    socket?.send(JSONObject().put("type", type).put("data", data).toString())
  }

  private fun handle(text: String) {
    val msg = runCatching { JSONObject(text) }.getOrNull() ?: return
    when (msg.optString("type")) {
      "ready" -> listener.onReady(msg.optBoolean("mocks"))
      "speech_started" -> listener.onSpeechStarted()
      "transcript" -> listener.onTranscript(msg.optString("text"))
      "detected" -> {
        val d = msg.optJSONObject("detected") ?: JSONObject()
        listener.onDetected(d.nullable("concept"), d.nullable("mistake"), d.nullable("step"))
        msg.optString("caption").takeIf { it.isNotBlank() }?.let(listener::onCaption)
      }
      "audio" -> runCatching { Base64.decode(msg.optString("data"), Base64.DEFAULT) }
        .getOrNull()?.let(listener::onAudio)
      "reply_text" -> listener.onReplyText(msg.optString("text"))
      "photo_request" -> {
        listener.onPhotoRequest(msg.optString("text"))
        msg.optString("caption").takeIf { it.isNotBlank() }?.let(listener::onCaption)
      }
      "error" -> listener.onError(msg.optString("message", "Live error."))
    }
  }

  private fun JSONObject.nullable(key: String): String? = if (isNull(key)) null else optString(key)
}
