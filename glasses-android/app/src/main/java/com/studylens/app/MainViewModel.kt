package com.studylens.app

import android.app.Application
import android.os.SystemClock
import androidx.camera.view.PreviewView
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.viewModelScope
import com.studylens.app.audio.PcmMic
import com.studylens.app.audio.PcmPlayer
import com.studylens.app.audio.PushToTalkRecorder
import com.studylens.app.audio.ReplyPlayer
import com.studylens.app.live.LiveClient
import com.studylens.app.live.LiveListener
import com.studylens.app.net.AskClient
import com.studylens.app.net.AskReply
import com.studylens.app.source.FrameSource
import com.studylens.app.source.GlassesHost
import com.studylens.app.source.GlassesSource
import com.studylens.app.source.PhoneCameraSource
import com.studylens.app.source.SourceKind
import com.studylens.app.source.prepareGlasses
import java.lang.ref.WeakReference
import java.util.UUID
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class Mode(val wire: String, val label: String) {
  HINT("hint", "Indice"),
  CHECK("check", "Vérifier"),
  EXERCISE("exercise", "Exercice"),
}

data class UiState(
  val baseUrl: String,
  val studentId: String,
  val source: SourceKind = SourceKind.PHONE,
  val mode: Mode = Mode.HINT,
  val recording: Boolean = false,
  val busy: Boolean = false,
  val mocks: Boolean? = null,
  val status: String = "Connexion au Live…",
  val reply: AskReply? = null,
  /** Time from releasing the button to the reply arriving, for the latency target. */
  val replyMs: Long? = null,
  /** Live mode: mic open, a frame per second, voice answers (contracts/live.json). */
  val live: Boolean = false,
  /** The tutor can't read the page from the live frames and asked for a sharp photo. */
  val photoRequested: Boolean = false,
  val sendingCourse: Boolean = false,
  /** The tutor's rule at work, shown over the camera view for the demo video ("Hint 1 of 3"...). */
  val caption: String? = null,
  /** The tutor's voice plays as media so the screen recorder captures it (headphones advised). */
  val recordingMode: Boolean = false,
)

private const val MAX_RECONNECTS = 5
private const val AUTO_PHOTO_DELAY_MS = 2000L  // photo_request -> sharp photo, while the student holds still
private const val LIVE_STATUS = "Live : montre ta feuille. Le tuteur regarde et te dit s'il voit une erreur."

/** Push-to-talk: press starts recording, release grabs a photo, stops recording and posts both. */
class MainViewModel(app: Application) : AndroidViewModel(app) {
  private val settings = Settings(app)
  private val recorder = PushToTalkRecorder(app)
  private val player = ReplyPlayer(app)
  private val glasses = GlassesSource()
  private val sources: Map<SourceKind, FrameSource> =
    mapOf(SourceKind.PHONE to PhoneCameraSource(app), SourceKind.GLASSES to glasses)

  /** Set by MainActivity: registration and permissions for the glasses go through the Meta AI app. */
  var glassesHost: GlassesHost? = null

  /** What the glasses see, shown in place of the phone camera when Glasses is selected. */
  val glassesPreview = glasses.preview
  val glassesStatus = glasses.status
  private val sessionId = UUID.randomUUID().toString()

  private val _state = MutableStateFlow(UiState(settings.baseUrl, settings.studentId, recordingMode = settings.recordingMode))
  val state: StateFlow<UiState> = _state

  // The activity and its preview view die on rotation while this view model lives on:
  // hold them weakly so a finished activity can be freed.
  private var owner: WeakReference<LifecycleOwner>? = null
  private var preview: WeakReference<PreviewView>? = null

  init {
    checkBackend()
    glasses.onGlassesAppUpdateRequired = {
      val problem = glassesHost?.openGlassesAppUpdate()
      if (problem != null) {
        _state.update { it.copy(status = "Lunettes : ouvre Meta AI > Connexions d'apps pour mettre à jour ($problem).") }
      }
    }
    glasses.onFirmwareUpdateRequired = {
      val problem = glassesHost?.openFirmwareUpdate()
      if (problem != null) {
        _state.update { it.copy(status = "Lunettes : mets-les à jour dans Meta AI ($problem).") }
      }
    }
  }

  private var autoStarted = false

  fun bindCamera(owner: LifecycleOwner, preview: PreviewView) {
    this.owner = WeakReference(owner)
    this.preview = WeakReference(preview)
    currentSource().start(owner, preview)
    // Adam, Dec 12: no button to start. Live opens with the app: the tutor watches the page all
    // the time and speaks up by itself when it sees a mistake (server side: PR #43).
    if (!autoStarted) {
      autoStarted = true
      viewModelScope.launch {
        delay(800)  // let the camera start before the first frame is asked for
        if (!_state.value.live) {
          userStoppedLive = false
          startLive()
        }
      }
    }
  }

  fun selectSource(kind: SourceKind) {
    if (kind == _state.value.source) {
      // Tapping Lunettes again retries the glasses (a stopped session can't restart by itself),
      // e.g. after updating the glasses' app in Meta AI.
      if (kind == SourceKind.GLASSES) {
        glasses.stop()
        val o = owner?.get()
        val p = preview?.get()
        if (o != null && p != null) glasses.start(o, p)
      }
      return
    }
    if (kind == SourceKind.GLASSES) {
      val host = glassesHost ?: return
      _state.update { it.copy(status = "Connexion aux lunettes…") }
      viewModelScope.launch {
        val problem = runCatching { prepareGlasses(host) }.getOrElse { "Lunettes : ${it.message}" }
        if (problem != null) {
          _state.update { it.copy(status = problem) }
        } else {
          // Clear "Connexion aux lunettes…": the glasses' own state shows on the preview from here.
          _state.update { it.copy(status = "Lunettes prêtes : regarde ta feuille.") }
          switchSource(kind)
        }
      }
      return
    }
    switchSource(kind)
  }

  private fun switchSource(kind: SourceKind) {
    val next = sources.getValue(kind)
    currentSource().stop()
    _state.update { it.copy(source = kind) }
    val o = owner?.get()
    val p = preview?.get()
    if (o != null && p != null) next.start(o, p)
    if (_state.value.live) {  // restart Live so the new source's mic and frames are used
      stopLive()
      startLive()
    }
  }

  fun selectMode(mode: Mode) = _state.update { it.copy(mode = mode) }

  /** For filming: the tutor's voice as media sound, which the screen recorder captures. */
  fun toggleRecordingMode() {
    settings.recordingMode = !settings.recordingMode
    if (liveClient != null) {  // swap the player now, not at the next Live
      pcmPlayer?.release()
      pcmPlayer = PcmPlayer(settings.recordingMode)
    }
    _state.update {
      it.copy(recordingMode = settings.recordingMode,
        status = if (settings.recordingMode) "Mode enregistrement : l'enregistreur d'écran entend le tuteur. Mets un casque." else it.status)
    }
  }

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
          // While Live runs, its own status stays on screen.
          it.copy(mocks = mocks, status = if (it.live) it.status else if (mocks) "Connecté (mode démo)." else "Connecté.")
        }
      } catch (e: Exception) {
        _state.update { it.copy(mocks = null, status = "Impossible de joindre ${settings.baseUrl}. Vérifie l'adresse dans Réglages.") }
      }
    }
  }

  fun onPressStart() {
    if (_state.value.busy || recorder.isRecording) return
    player.stop()
    try {
      recorder.start()
      _state.update { it.copy(recording = true, status = "Je t'écoute…") }
    } catch (e: Exception) {
      _state.update { it.copy(status = "Impossible de démarrer le micro.") }
    }
  }

  fun onPressEnd() {
    if (!recorder.isRecording) return
    _state.update { it.copy(recording = false, busy = true, status = "Je regarde ta feuille…") }
    val releasedAt = SystemClock.elapsedRealtime()
    viewModelScope.launch {
      // Take the photo right away, while the student still points at the page.
      val photo = async { runCatching { currentSource().grabJpeg(FrameSource.MAX_SIDE, FrameSource.JPEG_QUALITY) } }
      val audio = recorder.stop()
      // Exercise mode doesn't look at the page, so a failed photo needn't stop it.
      val jpeg = photo.await().getOrNull() ?: if (_state.value.mode == Mode.EXERCISE) ByteArray(0) else null
      when {
        audio == null -> done("Maintiens le bouton un peu plus longtemps pendant que tu parles.")
        jpeg == null -> done("Impossible de prendre la photo. Réessaie.")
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
        it.copy(busy = false, reply = reply, replyMs = ms, status = if (reply.error != null) "Réponse de secours." else "")
      }
      player.play(reply.replyAudioUrl, reply.replyText, preferVoice = s.mocks == true)
    } catch (e: Exception) {
      done("Impossible de joindre le tuteur. Vérifie le Wi-Fi et l'adresse dans Réglages.")
    }
  }

  private fun done(status: String) = _state.update { it.copy(busy = false, status = status) }

  private fun currentSource() = sources.getValue(_state.value.source)

  // ---- Live mode ----------------------------------------------------------------------------

  private var liveClient: LiveClient? = null
  private var mic: PcmMic? = null
  private var pcmPlayer: PcmPlayer? = null
  private var frameJob: Job? = null
  private var liveMocks = false
  private var liveReply = AskReply("", "", null, null, null, null, false, null)

  /** The student stopped Live on purpose: don't reconnect by ourselves. */
  private var userStoppedLive = false
  private var reconnectTries = 0
  /** Bumped at each start and stop, so a closed socket's late callbacks can't stop the new one. */
  @Volatile private var liveGen = 0

  fun toggleLive() {
    if (_state.value.live) {
      userStoppedLive = true
      stopLive()
      _state.update { it.copy(status = "Live arrêté. Touche « Démarrer le Live » pour reprendre.") }
    } else {
      userStoppedLive = false
      reconnectTries = 0
      startLive()
    }
  }

  private fun listenerFor(gen: Int): LiveListener = object : LiveListener by liveListener {
    override fun onReady(mocks: Boolean) { if (gen == liveGen) liveListener.onReady(mocks) }
    override fun onError(message: String) { if (gen == liveGen) liveListener.onError(message) }
    override fun onClosed() { if (gen == liveGen) liveListener.onClosed() }
  }

  private fun startLive() {
    if (_state.value.busy || recorder.isRecording) return
    player.stop()
    liveGen += 1
    val client = LiveClient(settings.baseUrl, settings.studentId, sessionId, listenerFor(liveGen))
    liveClient = client
    pcmPlayer = PcmPlayer(settings.recordingMode)
    liveReply = AskReply("", "", null, null, null, null, false, null)
    _state.update { it.copy(live = true, reply = null, replyMs = null, status = "Connexion au Live…") }
    client.connect()
  }

  /** Live mode: one sharp, full-resolution photo of the page (after photo_request, or any time). */
  fun sendSharpPhoto() {
    val client = liveClient ?: return
    _state.update { it.copy(status = "Je prends une photo nette…") }
    viewModelScope.launch {
      val jpeg = runCatching { currentSource().grabJpeg(FrameSource.PHOTO_SIDE, FrameSource.PHOTO_QUALITY) }.getOrNull()
      if (jpeg == null) {
        _state.update { it.copy(status = "Impossible de prendre la photo. Ne bouge pas et réessaie.") }
        return@launch
      }
      client.sendPhoto(jpeg)
      _state.update { it.copy(photoRequested = false, status = "Photo envoyée. Le tuteur la lit.") }
    }
  }

  /** The teacher's course: pasted text, or a photo of the course page taken with the camera. */
  fun sendCourse(title: String, text: String, withPhoto: Boolean) {
    if (_state.value.sendingCourse) return
    _state.update { it.copy(sendingCourse = true, status = "Sending the course…") }
    viewModelScope.launch {
      val status = try {
        val photo = if (withPhoto) currentSource().grabJpeg(FrameSource.PHOTO_SIDE, FrameSource.PHOTO_QUALITY) else null
        val chars = AskClient(settings.baseUrl).uploadCourse(settings.studentId, title, text, photo)
        "Course saved ($chars characters). The tutor will follow it."
      } catch (e: Exception) {
        e.message ?: "Couldn't send the course."
      }
      _state.update { it.copy(sendingCourse = false, status = status) }
    }
  }

  private var captionJob: Job? = null
  private var autoPhotoJob: Job? = null  // the sharp photo taken by itself after photo_request

  private fun stopLive() {
    liveGen += 1
    frameJob?.cancel()
    frameJob = null
    captionJob?.cancel()
    captionJob = null
    autoPhotoJob?.cancel()
    autoPhotoJob = null
    glasses.audioSink = null
    mic?.stop()
    mic = null
    liveClient?.close()
    liveClient = null
    pcmPlayer?.release()
    pcmPlayer = null
    player.stop()
    _state.update { it.copy(live = false, photoRequested = false, caption = null, status = "Maintiens le bouton et pose ta question.") }
  }

  private val liveListener = object : LiveListener {
    override fun onReady(mocks: Boolean) {
      liveMocks = mocks
      reconnectTries = 0
      val client = liveClient ?: return
      if (_state.value.source == SourceKind.GLASSES) {
        // The glasses' own mic when it streams; otherwise the phone's mic (headphones advised).
        glasses.audioSink = { pcm -> client.sendAudio(pcm) }
        viewModelScope.launch {
          delay(2500)
          if (liveClient === client && !glasses.hasAudio) {
            glasses.audioSink = null
            startPhoneMic(client)
            _state.update { it.copy(status = "Micro des lunettes indisponible : j'utilise celui du téléphone.") }
          }
        }
      } else {
        startPhoneMic(client)
      }
      frameJob = viewModelScope.launch {
        while (isActive) {  // about one frame a second; the server keeps only the latest
          runCatching { currentSource().grabJpeg(FrameSource.LIVE_SIDE, FrameSource.LIVE_QUALITY) }
            .getOrNull()?.let(client::sendFrame)
          delay(1000)
        }
      }
      _state.update { it.copy(status = LIVE_STATUS) }
    }

    private fun startPhoneMic(client: LiveClient) {
      mic = PcmMic { pcm -> client.sendAudio(pcm) }.also { m ->
        runCatching { m.start() }.onFailure { onError("Impossible d'ouvrir le micro.") }
      }
    }

    override fun onSpeechStarted() {
      pcmPlayer?.interrupt()  // the student talks over the tutor: go quiet at once
      player.stop()
      _state.update { it.copy(status = "Je t'écoute…") }
    }

    override fun onTranscript(text: String) = showLive(liveReply.copy(transcript = text, replyText = ""))

    override fun onDetected(concept: String?, mistake: String?, step: String?) =
      showLive(liveReply.copy(concept = concept, mistake = mistake, step = step))

    override fun onAudio(pcm: ByteArray) {
      pcmPlayer?.write(pcm)
    }

    override fun onReplyText(text: String) {
      showLive(liveReply.copy(replyText = text))
      if (liveMocks) player.say(text)  // demo mode sends no audio
      _state.update { it.copy(status = LIVE_STATUS) }
    }

    override fun onPhotoRequest(text: String) {
      // Adam's stage script (Dec 13): the photo is taken by itself about 2 s later, so the student
      // only holds still. The « Photo nette » button stays as the fallback.
      _state.update { it.copy(photoRequested = true, status = "Ne bouge pas, je prends une photo nette…") }
      autoPhotoJob?.cancel()
      autoPhotoJob = viewModelScope.launch {
        delay(AUTO_PHOTO_DELAY_MS)
        if (_state.value.live && _state.value.photoRequested) sendSharpPhoto()
      }
    }

    override fun onCaption(text: String) {
      _state.update { it.copy(caption = text) }
      captionJob?.cancel()
      captionJob = viewModelScope.launch {
        delay(6000)
        _state.update { if (it.caption == text) it.copy(caption = null) else it }
      }
    }

    override fun onError(message: String) = _state.update { it.copy(status = message) }

    override fun onClosed() {
      if (!_state.value.live) return
      viewModelScope.launch {
        stopLive()
        if (userStoppedLive) return@launch
        if (reconnectTries < MAX_RECONNECTS) {  // the Wi-Fi or the laptop dropped: come back by ourselves
          reconnectTries += 1
          _state.update { it.copy(status = "Connexion perdue, je me reconnecte… ($reconnectTries/$MAX_RECONNECTS)") }
          delay(2000)
          if (!userStoppedLive && !_state.value.live) startLive()
        } else {
          _state.update { it.copy(status = "Live arrêté : vérifie le Wi-Fi et l'adresse, puis touche « Démarrer le Live ».") }
        }
      }
    }
  }

  private fun showLive(reply: AskReply) {
    liveReply = reply
    _state.update { it.copy(reply = reply) }
  }

  override fun onCleared() {
    userStoppedLive = true
    stopLive()
    recorder.release()
    player.shutdown()
    currentSource().stop()
    owner = null
    preview = null
  }
}
