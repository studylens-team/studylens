package com.studylens.app

import android.app.Application
import android.os.SystemClock
import androidx.camera.view.PreviewView
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.viewModelScope
import com.studylens.app.audio.PushToTalkRecorder
import com.studylens.app.audio.ReplyPlayer
import com.studylens.app.net.AskClient
import com.studylens.app.net.AskReply
import com.studylens.app.source.FrameSource
import com.studylens.app.source.GlassesSource
import com.studylens.app.source.PhoneCameraSource
import com.studylens.app.source.SourceKind
import java.lang.ref.WeakReference
import java.util.UUID
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class Mode(val wire: String, val label: String) {
  HINT("hint", "Hint"),
  CHECK("check", "Check my work"),
  EXERCISE("exercise", "Exercise"),
}

data class UiState(
  val baseUrl: String,
  val studentId: String,
  val source: SourceKind = SourceKind.PHONE,
  val mode: Mode = Mode.HINT,
  val recording: Boolean = false,
  val busy: Boolean = false,
  val mocks: Boolean? = null,
  val status: String = "Hold the button and ask your question.",
  val reply: AskReply? = null,
  /** Time from releasing the button to the reply arriving, for the latency target. */
  val replyMs: Long? = null,
)

/** Push-to-talk: press starts recording, release grabs a photo, stops recording and posts both. */
class MainViewModel(app: Application) : AndroidViewModel(app) {
  private val settings = Settings(app)
  private val recorder = PushToTalkRecorder(app)
  private val player = ReplyPlayer(app)
  private val sources: Map<SourceKind, FrameSource> =
    mapOf(SourceKind.PHONE to PhoneCameraSource(app), SourceKind.GLASSES to GlassesSource())
  private val sessionId = UUID.randomUUID().toString()

  private val _state = MutableStateFlow(UiState(settings.baseUrl, settings.studentId))
  val state: StateFlow<UiState> = _state

  // The activity and its preview view die on rotation while this view model lives on:
  // hold them weakly so a finished activity can be freed.
  private var owner: WeakReference<LifecycleOwner>? = null
  private var preview: WeakReference<PreviewView>? = null

  init {
    checkBackend()
  }

  fun bindCamera(owner: LifecycleOwner, preview: PreviewView) {
    this.owner = WeakReference(owner)
    this.preview = WeakReference(preview)
    currentSource().start(owner, preview)
  }

  fun selectSource(kind: SourceKind) {
    val next = sources.getValue(kind)
    if (!next.available) {
      _state.update { it.copy(status = "${next.label} aren't connected in this build yet.") }
      return
    }
    currentSource().stop()
    _state.update { it.copy(source = kind) }
    val o = owner?.get()
    val p = preview?.get()
    if (o != null && p != null) next.start(o, p)
  }

  fun selectMode(mode: Mode) = _state.update { it.copy(mode = mode) }

  fun saveSettings(baseUrl: String, studentId: String) {
    settings.baseUrl = baseUrl
    settings.studentId = studentId
    _state.update { it.copy(baseUrl = settings.baseUrl, studentId = settings.studentId) }
    checkBackend()
  }

  fun checkBackend() {
    viewModelScope.launch {
      try {
        val mocks = AskClient(settings.baseUrl).healthMocks()
        _state.update {
          it.copy(mocks = mocks, status = if (mocks) "Connected (demo mode)." else "Connected.")
        }
      } catch (e: Exception) {
        _state.update { it.copy(mocks = null, status = "Can't reach ${settings.baseUrl}. Check the address in Settings.") }
      }
    }
  }

  fun onPressStart() {
    if (_state.value.busy || recorder.isRecording) return
    player.stop()
    try {
      recorder.start()
      _state.update { it.copy(recording = true, status = "Listening…") }
    } catch (e: Exception) {
      _state.update { it.copy(status = "Couldn't start the microphone.") }
    }
  }

  fun onPressEnd() {
    if (!recorder.isRecording) return
    _state.update { it.copy(recording = false, busy = true, status = "Looking at your page…") }
    val releasedAt = SystemClock.elapsedRealtime()
    viewModelScope.launch {
      // Take the photo right away, while the student still points at the page.
      val photo = async { runCatching { currentSource().grabJpeg() } }
      val audio = recorder.stop()
      // Exercise mode doesn't look at the page, so a failed photo needn't stop it.
      val jpeg = photo.await().getOrNull() ?: if (_state.value.mode == Mode.EXERCISE) ByteArray(0) else null
      when {
        audio == null -> done("Hold the button a little longer while you speak.")
        jpeg == null -> done("Couldn't take the photo. Try again.")
        else -> send(jpeg, audio, releasedAt)
      }
    }
  }

  private suspend fun send(jpeg: ByteArray, audio: ByteArray, releasedAt: Long) {
    val s = _state.value
    try {
      val reply = AskClient(settings.baseUrl).ask(jpeg, audio, settings.studentId, sessionId, s.mode.wire)
      val ms = SystemClock.elapsedRealtime() - releasedAt
      _state.update {
        it.copy(busy = false, reply = reply, replyMs = ms, status = if (reply.error != null) "Answered with a fallback." else "")
      }
      player.play(reply.replyAudioUrl, reply.replyText, preferVoice = s.mocks == true)
    } catch (e: Exception) {
      done("Couldn't reach the tutor. Check the Wi-Fi and the address in Settings.")
    }
  }

  private fun done(status: String) = _state.update { it.copy(busy = false, status = status) }

  private fun currentSource() = sources.getValue(_state.value.source)

  override fun onCleared() {
    recorder.release()
    player.shutdown()
    currentSource().stop()
    owner = null
    preview = null
  }
}
