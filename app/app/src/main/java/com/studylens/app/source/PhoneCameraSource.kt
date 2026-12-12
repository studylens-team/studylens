package com.studylens.app.source

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import java.io.ByteArrayOutputStream
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext

/** Back camera through CameraX: a live preview, and a still taken when the button is released. */
class PhoneCameraSource(private val context: Context) : FrameSource {
  override val label = "Phone"
  override val available = true

  private var provider: ProcessCameraProvider? = null
  private var capture: ImageCapture? = null

  override fun start(owner: LifecycleOwner, preview: PreviewView) {
    val future = ProcessCameraProvider.getInstance(context)
    future.addListener({
      val cameraProvider = future.get()
      val previewUseCase = Preview.Builder().build().also { it.setSurfaceProvider(preview.surfaceProvider) }
      val captureUseCase = ImageCapture.Builder()
        .setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY)
        .build()
      cameraProvider.unbindAll()
      cameraProvider.bindToLifecycle(owner, CameraSelector.DEFAULT_BACK_CAMERA, previewUseCase, captureUseCase)
      provider = cameraProvider
      capture = captureUseCase
    }, ContextCompat.getMainExecutor(context))
  }

  override fun stop() {
    provider?.unbindAll()
    provider = null
    capture = null
  }

  override suspend fun grabJpeg(maxSide: Int, quality: Int): ByteArray {
    val useCase = capture ?: error("Camera isn't ready yet")
    val image = suspendCancellableCoroutine<ImageProxy> { cont ->
      useCase.takePicture(ContextCompat.getMainExecutor(context), object : ImageCapture.OnImageCapturedCallback() {
        override fun onCaptureSuccess(image: ImageProxy) = cont.resume(image)
        override fun onError(exception: ImageCaptureException) = cont.resumeWithException(exception)
      })
    }
    return withContext(Dispatchers.Default) { image.use { toUprightJpeg(it, maxSide, quality) } }
  }

  /** CameraX hands back a JPEG plus a rotation; the model reads the page better upright. */
  private fun toUprightJpeg(image: ImageProxy, maxSide: Int, quality: Int): ByteArray {
    val buffer = image.planes[0].buffer
    val bytes = ByteArray(buffer.remaining()).also { buffer.get(it) }
    var bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
    val scale = maxSide.toFloat() / maxOf(bitmap.width, bitmap.height)
    val matrix = Matrix().apply {
      if (scale < 1f) postScale(scale, scale)
      postRotate(image.imageInfo.rotationDegrees.toFloat())
    }
    bitmap = Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, matrix, true)
    return ByteArrayOutputStream().use { out ->
      bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
      out.toByteArray()
    }
  }
}
