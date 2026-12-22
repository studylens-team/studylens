package com.studylens.app.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.speech.tts.TextToSpeech
import java.util.Locale

/**
 * Plays the tutor's spoken reply from reply_audio_url. In mock mode the backend's demo mp3 is
 * silent, so the reply text is read aloud with the phone's own voice instead; that is also the
 * fallback when there's no audio URL or it won't play.
 */
class ReplyPlayer(context: Context) {
  private var player: MediaPlayer? = null
  private var ttsReady = false
  private val tts: TextToSpeech

  init {
    lateinit var engine: TextToSpeech
    engine = TextToSpeech(context.applicationContext) { status ->
      ttsReady = status == TextToSpeech.SUCCESS
      if (ttsReady) engine.language = Locale.US  // English, like the tutor's default language (contracts/settings.json)
    }
    tts = engine
  }

  fun play(audioUrl: String?, text: String, preferVoice: Boolean) {
    stop()
    if (preferVoice || audioUrl == null) {
      speak(text)
      return
    }
    player = MediaPlayer().apply {
      setAudioAttributes(
        AudioAttributes.Builder()
          .setUsage(AudioAttributes.USAGE_MEDIA)
          .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
          .build(),
      )
      setOnPreparedListener { it.start() }
      setOnErrorListener { mp, _, _ ->
        mp.release()
        player = null
        speak(text)
        true
      }
      setOnCompletionListener {
        it.release()
        player = null
      }
      try {
        setDataSource(audioUrl)
        prepareAsync()
      } catch (e: Exception) {
        release()
        player = null
        speak(text)
      }
    }
  }

  fun stop() {
    player?.release()
    player = null
    if (ttsReady) tts.stop()
  }

  fun shutdown() {
    stop()
    tts.shutdown()
  }

  /** Live demo mode: read a reply aloud with the phone's voice (no audio comes from the server). */
  fun say(text: String) = speak(text)

  private fun speak(text: String) {
    if (ttsReady && text.isNotBlank()) tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "reply")
  }
}
