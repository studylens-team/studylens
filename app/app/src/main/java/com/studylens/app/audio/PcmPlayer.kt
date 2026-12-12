package com.studylens.app.audio

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import java.util.concurrent.LinkedBlockingQueue

/**
 * DRAFT. Plays the tutor's streamed voice (PCM 16-bit, 24 kHz, mono). The server sends audio
 * faster than real time, so chunks wait in a queue and one thread writes them in order;
 * [interrupt] empties the queue and goes quiet at once when the student starts talking.
 */
class PcmPlayer(recordingMode: Boolean = false) {
  // Normal use: a voice call stream, so the phone's echo cancellation keeps the tutor out of the
  // mic. Recording mode: a media stream, because Android's screen recorder only captures media
  // sound (it skips voice calls). Use headphones then, so the mic doesn't hear the tutor.
  private val track = AudioTrack.Builder()
    .setAudioAttributes(
      AudioAttributes.Builder()
        .setUsage(if (recordingMode) AudioAttributes.USAGE_MEDIA else AudioAttributes.USAGE_VOICE_COMMUNICATION)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        .build(),
    )
    .setAudioFormat(
      AudioFormat.Builder()
        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
        .setSampleRate(PcmMic.SAMPLE_RATE)
        .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
        .build(),
    )
    .setTransferMode(AudioTrack.MODE_STREAM)
    .setBufferSizeInBytes(PcmMic.SAMPLE_RATE * 2)  // one second
    .build()
  private val queue = LinkedBlockingQueue<ByteArray>()
  @Volatile private var running = true
  private val writer = Thread {
    while (running) {
      val pcm = try { queue.take() } catch (e: InterruptedException) { break }
      if (track.playState != AudioTrack.PLAYSTATE_PLAYING) track.play()
      track.write(pcm, 0, pcm.size)  // blocks until there is room: keeps the order and the pace
    }
  }.apply { start() }

  fun write(pcm: ByteArray) {
    queue.put(pcm)
  }

  /** The student started talking: drop what's queued and what's in the track. */
  fun interrupt() {
    queue.clear()
    track.pause()
    track.flush()
  }

  fun release() {
    running = false
    writer.interrupt()
    queue.clear()
    runCatching { track.stop() }
    track.release()
  }
}
