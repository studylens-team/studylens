package com.studylens.app.source

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageFormat
import android.graphics.Rect
import android.graphics.YuvImage
import android.util.Log
import androidx.camera.view.PreviewView
import androidx.lifecycle.LifecycleOwner
import com.meta.wearable.dat.camera.Camera
import com.meta.wearable.dat.camera.addCamera
import com.meta.wearable.dat.camera.types.AudioCodec
import com.meta.wearable.dat.camera.types.AudioSampleRate
import com.meta.wearable.dat.camera.types.PhotoData
import com.meta.wearable.dat.camera.types.StreamConfiguration
import com.meta.wearable.dat.camera.types.VideoFrame
import com.meta.wearable.dat.camera.types.VideoQuality
import com.meta.wearable.dat.core.Wearables
import com.meta.wearable.dat.core.selectors.AutoDeviceSelector
import com.meta.wearable.dat.core.session.DeviceSession
import com.meta.wearable.dat.core.session.DeviceSessionState
import com.meta.wearable.dat.core.types.DeviceSessionError
import com.meta.wearable.dat.core.types.Permission
import com.meta.wearable.dat.core.types.PermissionStatus
import com.meta.wearable.dat.core.types.RegistrationState
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import com.meta.wearable.dat.core.types.DeviceCompatibility
import com.meta.wearable.dat.core.types.DeviceIdentifier
import kotlinx.coroutines.CoroutineExceptionHandler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancelChildren
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Ray-Ban Meta glasses through the Meta Wearables Device Access Toolkit (mwdat 1.1.1).
 *
 * Built against mwdat 1.1.1; session order follows Meta's CameraAccess sample.
 * The app must be registered in the Meta AI app and have the glasses' camera permission first
 * ([prepareGlasses], called when the student taps "Glasses"; see docs/GLASSES.md).
 *
 * - Live frames: the glasses stream video (720 x 1280, 15 fps, all shown on screen); [grabJpeg] turns the latest frame
 *   into a JPEG, so live mode keeps sending about one a second, exactly as with the phone.
 * - Sharp photo: [grabJpeg] at [FrameSource.PHOTO_SIDE] asks the glasses for a real photo
 *   (capturePhoto), and falls back to the latest frame.
 * - Microphone: the same stream can carry the glasses' mic (PCM 48 kHz mono). [audioSink] gets it
 *   down-sampled to the 24 kHz the server wants. When the glasses send no audio, MainViewModel
 *   uses the phone's mic instead (headphones advised).
 */
class GlassesSource : FrameSource {
  override val label = "Glasses"
  override val available = true

  // A failure inside one flow (a missing audio track, a bad frame) is logged, never a crash.
  private val scope = CoroutineScope(
    SupervisorJob() + Dispatchers.Default + CoroutineExceptionHandler { _, e -> Log.w(TAG, "glasses: $e") },
  )
  private var session: DeviceSession? = null
  /** The previous session while it shuts down: a new one waits for it (as in Meta's sample). */
  @Volatile private var stopping: DeviceSession? = null
  private var startJob: Job? = null
  private val selector = AutoDeviceSelector()

  // Linked glasses and what the toolkit knows about them, watched for as long as the app runs.
  private val monitorScope = CoroutineScope(
    SupervisorJob() + Dispatchers.Default + CoroutineExceptionHandler { _, e -> Log.w(TAG, "glasses monitor: $e") },
  )
  private var monitoring = false
  private val deviceJobs = mutableMapOf<DeviceIdentifier, Job>()
  @Volatile private var compatibility: DeviceCompatibility? = null
  /** A problem the student must fix (an update): later state changes don't hide its message. */
  @Volatile private var blocked = false
  private var camera: Camera? = null
  @Volatile private var latest: VideoFrame? = null
  @Volatile private var lastAudioAt = 0L

  /**
   * Set by MainViewModel: opens Meta AI on the page that updates the toolkit's app on the glasses
   * (App Connections). Called when a session fails with DAT_APP_ON_THE_GLASSES_UPDATE_REQUIRED.
   */
  @Volatile var onGlassesAppUpdateRequired: (() -> Unit)? = null
  private var updatePageOpened = false

  /** Set by MainViewModel: opens Meta AI's firmware update page (glasses older than the toolkit needs). */
  @Volatile var onFirmwareUpdateRequired: (() -> Unit)? = null

  /** Live mode sets this to receive the glasses' mic (PCM 16-bit, 24 kHz, mono); null drops it. */
  @Volatile var audioSink: ((ByteArray) -> Unit)? = null

  private val _status = MutableStateFlow("Lunettes : non connectées")
  /** Short text for the screen: connecting, streaming, or what went wrong. */
  val status: StateFlow<String> = _status

  private val _preview = MutableStateFlow<Bitmap?>(null)
  /** What the glasses see, about twice a second, shown on the phone instead of its own camera. */
  val preview: StateFlow<Bitmap?> = _preview

  /** True while the glasses' mic sent audio in the last 2 seconds. */
  val hasAudio: Boolean get() = System.currentTimeMillis() - lastAudioAt < 2000

  override fun start(owner: LifecycleOwner, preview: PreviewView) {
    if (session != null || startJob?.isActive == true) return
    _status.value = "Lunettes : connexion…"
    updatePageOpened = false
    blocked = false
    Log.i(TAG, "start: registration=${Wearables.registrationState.value}")
    monitorDevices()
    // Same order as Meta's CameraAccess sample: let the previous session finish stopping, wait for
    // an active pair of glasses, check the firmware, then create the session and start it.
    startJob = scope.launch {
      stopping?.let { old ->
        withTimeoutOrNull(SESSION_STOP_TIMEOUT_MS) { old.state.first { it == DeviceSessionState.STOPPED } }
          ?: Log.w(TAG, "previous session still ${old.state.value} after ${SESSION_STOP_TIMEOUT_MS} ms")
        stopping = null
      }
      val device = withTimeoutOrNull(DEVICE_WAIT_MS) { selector.activeDeviceFlow().firstOrNull { it != null } }
      Log.i(TAG, "active device: ${device ?: "none after ${DEVICE_WAIT_MS} ms"}")
      if (device == null) {
        _status.value = "Lunettes : aucune paire active. Allume-les, sors-les de l'étui, vérifie qu'elles sont " +
          "connectées dans Meta AI (Bluetooth activé), puis touche Lunettes à nouveau."
        return@launch
      }
      if (compatibility == DeviceCompatibility.DEVICE_UPDATE_REQUIRED) {
        firmwareUpdateRequired()
        return@launch
      }
      // Each failure below shows its own reason on screen and in Logcat (tag StudyLensGlasses), so a
      // camera that doesn't start says why. Note: in Developer Mode (ids "0") the toolkit always logs
      // "Failed to read metadata from manifest: ...APPLICATION_ID"; that line is expected, not the cause.
      Wearables.createSession(selector).fold(
        onSuccess = { created ->
          session = created
          // Subscribe before start() so no transition and no one-shot error is missed: the update
          // error below is delivered once. UNDISPATCHED collects right away, before start() runs.
          scope.launch(start = CoroutineStart.UNDISPATCHED) {
            created.errors.collect { onSessionError(it) }
          }
          scope.launch(start = CoroutineStart.UNDISPATCHED) {
            created.state.collect { state ->
              Log.i(TAG, "session state: $state")
              when (state) {
                DeviceSessionState.STARTED -> if (camera == null) openCamera(created)
                DeviceSessionState.STOPPED -> if (!blocked) _status.value = "Lunettes : déconnectées"
                else -> if (!blocked) _status.value = "Lunettes : ${state.name.lowercase()}…"
              }
            }
          }
          created.start()  // returns at once and connects in the background
        },
        onFailure = { error, _ ->
          Log.w(TAG, "createSession failed: $error (${error.description})")
          if (error == DeviceSessionError.DAT_APP_ON_THE_GLASSES_UPDATE_REQUIRED) {
            onSessionError(error)
          } else {
            _status.value = "Lunettes : pas de session (${error.description}). Vérifie qu'elles sont allumées, " +
              "connectées dans Meta AI, et que le mode développeur est activé."
          }
        },
      )
    }
  }

  private fun onSessionError(error: DeviceSessionError) {
    Log.w(TAG, "session error: $error (${error.description})")
    if (error == DeviceSessionError.DAT_APP_ON_THE_GLASSES_UPDATE_REQUIRED) {
      // The toolkit raises this when the glasses report no toolkit app, an app it can't launch, or
      // one older than it needs: not the firmware. The app lives under App Connections in Meta AI.
      // Logcat tag DAT:CORE:SessionChannel prints the app version the glasses reported.
      blocked = true
      _status.value = "Lunettes : l'app du toolkit sur les lunettes doit être mise à jour. " +
        "Meta AI > Connexions d'apps (App Connections) > mets à jour, puis touche Lunettes à nouveau."
      if (!updatePageOpened) {
        updatePageOpened = true
        onGlassesAppUpdateRequired?.let { open -> scope.launch(Dispatchers.Main) { open() } }
      }
    } else {
      _status.value = "Lunettes : ${error.description}"
    }
  }

  private fun firmwareUpdateRequired() {
    Log.w(TAG, "glasses firmware older than this toolkit needs (compatibility=DEVICE_UPDATE_REQUIRED)")
    blocked = true
    _status.value = "Lunettes : leur logiciel est trop ancien pour ce toolkit. Mets-les à jour dans Meta AI, " +
      "redémarre-les, puis touche Lunettes à nouveau."
    onFirmwareUpdateRequired?.let { open -> scope.launch(Dispatchers.Main) { open() } }
  }

  /**
   * Logs every linked pair of glasses and each change to its metadata (firmware, compatibility,
   * link), as Meta's sample watches it. Started once; runs for the whole app.
   */
  private fun monitorDevices() {
    if (monitoring) return
    monitoring = true
    monitorScope.launch {
      Wearables.devices.collect { ids ->
        Log.i(TAG, "devices: ${ids.size} linked")
        (deviceJobs.keys - ids).forEach { deviceJobs.remove(it)?.cancel() }
        if (ids.isEmpty()) compatibility = null
        for (id in ids - deviceJobs.keys) {
          val flow = Wearables.devicesMetadata[id] ?: continue
          deviceJobs[id] = monitorScope.launch {
            flow.collect { d ->
              Log.i(TAG, "device: ${d.name} type=${d.deviceType} link=${d.linkState} firmware=${d.firmwareInfo} " +
                "compatibility=${d.compatibility} battery=${d.batteryLevel}")
              compatibility = d.compatibility
            }
          }
        }
      }
    }
  }

  private fun openCamera(session: DeviceSession) {
    // Ask for the mic too; if the glasses refuse that configuration, stream video only.
    val withMic = StreamConfiguration(
      audioCodec = AudioCodec.PCM(AudioSampleRate.RATE_48000, 1),
      videoQuality = VideoQuality.HIGH,
      frameRate = FRAME_RATE,
    )
    val cam = session.addCamera(withMic).fold(
      onSuccess = { it },
      onFailure = { error, _ ->
        Log.w(TAG, "addCamera with mic failed: ${error.description}; trying video only")
        session.addCamera(StreamConfiguration(videoQuality = VideoQuality.HIGH, frameRate = FRAME_RATE)).fold(
          onSuccess = { it },
          onFailure = { error2, _ ->
            Log.w(TAG, "addCamera failed: ${error2.description}")
            _status.value = "Lunettes : caméra refusée (${error2.description}). " +
              "Autorise la caméra pour StudyLens dans l'app Meta AI."
            null
          },
        )
      },
    ) ?: return
    camera = cam
    val stream = cam.stream
    scope.launch {
      stream.errorStream.collect {
        Log.w(TAG, "stream error: ${it.description}")
        _status.value = "Lunettes : erreur vidéo (${it.description})"
      }
    }
    scope.launch {
      // Every frame goes to the on-screen preview, so the glasses' view is smooth for filming.
      // Live mode still sends about one frame a second to the server ([grabJpeg] on `latest`).
      // The conversion is a few milliseconds, done here while the frame's buffer is current.
      stream.videoStream.collect { frame ->
        if (frame.isCompressed || frame.isCodecConfig) return@collect
        latest = frame
        runCatching { i420ToBitmapHalf(frame) }.getOrNull()?.let { _preview.value = it }
      }
    }
    scope.launch {
      stream.audioStream.collect { frame ->
        lastAudioAt = System.currentTimeMillis()
        audioSink?.invoke(downsample48to24(frame.buffer))
      }
    }
    scope.launch {
      stream.state.collect {
        Log.i(TAG, "stream state: $it")
        _status.value = "Lunettes : ${it.name.lowercase()}"
      }
    }
    stream.start().onFailure { error, _ ->
      Log.w(TAG, "stream start failed: ${error.description}")
      _status.value = "Lunettes : la vidéo n'a pas démarré (${error.description})."
    }
  }

  override fun stop() {
    scope.coroutineContext.cancelChildren()
    startJob = null
    camera?.stop()
    camera = null
    // A stopped session can't restart: start() makes a new one, after this one reaches STOPPED.
    session?.let { old ->
      if (old.state.value != DeviceSessionState.STOPPED) {
        stopping = old
        if (old.state.value != DeviceSessionState.STOPPING) old.stop()
      }
    }
    session = null
    latest = null
    _preview.value = null
    _status.value = "Lunettes : non connectées"
  }

  override suspend fun grabJpeg(maxSide: Int, quality: Int): ByteArray {
    if (maxSide >= FrameSource.PHOTO_SIDE) capturePhoto(maxSide, quality)?.let { return it }
    val frame = latest ?: withTimeoutOrNull(3000) {
      while (latest == null) delay(100)
      latest
    } ?: error("The glasses aren't streaming yet")
    return withContext(Dispatchers.Default) { toJpeg(frameToBitmap(frame, maxSide), quality) }
  }

  /** A real photo from the glasses' camera, sharper than a video frame. Null if it fails. */
  private suspend fun capturePhoto(maxSide: Int, quality: Int): ByteArray? {
    val stream = camera?.stream ?: return null
    val photo = withTimeoutOrNull(8000) { stream.capturePhoto() }?.getOrNull() ?: return null
    return withContext(Dispatchers.Default) {
      val bitmap = when (photo) {
        is PhotoData.Bitmap -> photo.bitmap
        is PhotoData.HEIC -> {
          val data = photo.data.duplicate()
          val bytes = ByteArray(data.remaining()).also { data.get(it) }
          BitmapFactory.decodeByteArray(bytes, 0, bytes.size)  // Android reads HEIC since API 28
        }
      } ?: return@withContext null
      toJpeg(scaleDown(bitmap, maxSide), quality)
    }
  }

  companion object {
    private const val TAG = "StudyLensGlasses"
    private const val FRAME_RATE = 15  // allowed: 2, 7, 15, 24, 30; smooth preview, live sends ~1/s
    private const val SESSION_STOP_TIMEOUT_MS = 5_000L
    private const val DEVICE_WAIT_MS = 10_000L

    /**
     * Fast preview: I420 straight to a half-size ARGB bitmap (one pixel per chroma sample, so
     * no JPEG round trip). BT.601 video range, like the toolkit's decoder output.
     */
    fun i420ToBitmapHalf(frame: VideoFrame): Bitmap {
      val w = frame.width
      val h = frame.height
      val cw = w / 2
      val ch = h / 2
      val ySize = w * h
      val cSize = cw * ch
      val src = frame.buffer.duplicate()
      require(src.remaining() >= ySize + 2 * cSize) { "Short video frame" }
      val base = src.position()
      val pixels = IntArray(cSize)
      for (y in 0 until ch) {
        val yRow = base + (2 * y) * w
        val cRow = y * cw
        for (x in 0 until cw) {
          val c = (src.get(yRow + 2 * x).toInt() and 0xFF) - 16
          val d = (src.get(base + ySize + cRow + x).toInt() and 0xFF) - 128  // U
          val e = (src.get(base + ySize + cSize + cRow + x).toInt() and 0xFF) - 128  // V
          val c298 = 298 * maxOf(c, 0)
          val r = ((c298 + 409 * e + 128) shr 8).coerceIn(0, 255)
          val g = ((c298 - 100 * d - 208 * e + 128) shr 8).coerceIn(0, 255)
          val b = ((c298 + 516 * d + 128) shr 8).coerceIn(0, 255)
          pixels[cRow + x] = (0xFF shl 24) or (r shl 16) or (g shl 8) or b
        }
      }
      return Bitmap.createBitmap(pixels, cw, ch, Bitmap.Config.ARGB_8888)
    }

    /** The toolkit decodes video to I420 (YUV 4:2:0 planar): to NV21, JPEG, then a Bitmap. */
    fun frameToBitmap(frame: VideoFrame, maxSide: Int): Bitmap {
      val w = frame.width
      val h = frame.height
      val ySize = w * h
      val cSize = ySize / 4
      val src = frame.buffer.duplicate()
      require(src.remaining() >= ySize + 2 * cSize) { "Short video frame" }
      val i420 = ByteArray(ySize + 2 * cSize).also { src.get(it) }
      val nv21 = ByteArray(ySize + 2 * cSize)
      System.arraycopy(i420, 0, nv21, 0, ySize)
      for (i in 0 until cSize) {
        nv21[ySize + 2 * i] = i420[ySize + cSize + i]  // V
        nv21[ySize + 2 * i + 1] = i420[ySize + i]  // U
      }
      val jpeg = ByteArrayOutputStream().use { out ->
        YuvImage(nv21, ImageFormat.NV21, w, h, null).compressToJpeg(Rect(0, 0, w, h), 95, out)
        out.toByteArray()
      }
      return scaleDown(BitmapFactory.decodeByteArray(jpeg, 0, jpeg.size), maxSide)
    }

    fun scaleDown(bitmap: Bitmap, maxSide: Int): Bitmap {
      val scale = maxSide.toFloat() / maxOf(bitmap.width, bitmap.height)
      if (scale >= 1f) return bitmap
      return Bitmap.createScaledBitmap(bitmap, (bitmap.width * scale).toInt(), (bitmap.height * scale).toInt(), true)
    }

    fun toJpeg(bitmap: Bitmap, quality: Int): ByteArray = ByteArrayOutputStream().use { out ->
      bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
      out.toByteArray()
    }

    /** 16-bit PCM, 48 kHz mono to 24 kHz: the mean of each pair of samples. */
    fun downsample48to24(buffer: ByteBuffer): ByteArray {
      val src = buffer.duplicate().order(ByteOrder.LITTLE_ENDIAN)
      val pairs = src.remaining() / 4
      val out = ByteBuffer.allocate(pairs * 2).order(ByteOrder.LITTLE_ENDIAN)
      repeat(pairs) {
        val a = src.short.toInt()
        val b = src.short.toInt()
        out.putShort(((a + b) / 2).toShort())
      }
      return out.array()
    }
  }
}

/** Glasses steps that need the Activity: registration with the Meta AI app and permissions. */
interface GlassesHost {
  /** Opens the Meta AI app so the student approves StudyLens once. */
  fun startRegistration()

  /** Asks for a glasses permission through the Meta AI app; true when granted. */
  suspend fun requestPermission(permission: Permission): Boolean

  /** Opens Meta AI's App Connections page to update the toolkit's app on the glasses. Null when opened. */
  fun openGlassesAppUpdate(): String?

  /** Opens Meta AI's firmware update for the glasses. Null when opened. */
  fun openFirmwareUpdate(): String?

  /** True once the toolkit is initialised (after Android's Bluetooth permission, as in Meta's sample). */
  val ready: Boolean
}

/** Registration and camera permission before the glasses can stream. Null when ready, else what to do. */
suspend fun prepareGlasses(host: GlassesHost): String? {
  if (!host.ready) {
    return "Lunettes : autorise le Bluetooth (appareils à proximité) pour StudyLens dans les réglages Android, " +
      "puis touche Lunettes à nouveau."
  }
  if (Wearables.registrationState.value != RegistrationState.REGISTERED) {
    host.startRegistration()
    withTimeoutOrNull(60_000) { Wearables.registrationState.first { it == RegistrationState.REGISTERED } }
      ?: return "Lunettes : StudyLens n'est pas encore autorisé (état ${Wearables.registrationState.value}). " +
        "Active le mode développeur dans Meta AI, autorise StudyLens, puis touche Lunettes à nouveau."
  }
  if (!granted(Permission.CAMERA) && !host.requestPermission(Permission.CAMERA)) {
    return "Lunettes : autorise la caméra pour StudyLens dans l'app Meta AI, puis touche Lunettes à nouveau."
  }
  // The mic is optional: without it the phone's mic is used.
  if (!granted(Permission.MICROPHONE)) runCatching { host.requestPermission(Permission.MICROPHONE) }
  return null
}

private suspend fun granted(permission: Permission): Boolean =
  Wearables.checkPermissionStatus(permission).getOrNull() == PermissionStatus.Granted
