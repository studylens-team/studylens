package com.studylens.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import android.util.Log
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import com.meta.wearable.dat.core.Wearables
import com.meta.wearable.dat.core.types.Permission
import com.meta.wearable.dat.core.types.PermissionStatus
import com.meta.wearable.dat.core.types.WearablesError
import com.studylens.app.source.GlassesHost
import com.studylens.app.ui.MainScreen
import com.studylens.app.ui.PermissionScreen
import kotlinx.coroutines.CompletableDeferred

class MainActivity : ComponentActivity() {
  private val viewModel: MainViewModel by viewModels()
  private var granted by mutableStateOf(false)

  private val askPermissions =
    registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
      granted = REQUIRED.all { result[it] ?: isGranted(it) }
      initializeWearables()
    }

  /**
   * Meta's sample initialises the toolkit only once Android has granted Bluetooth: it reaches the
   * glasses over Bluetooth, so starting it earlier can leave it without the device list.
   */
  private var wearablesReady = false

  private fun initializeWearables() {
    if (wearablesReady || !isGranted(Manifest.permission.BLUETOOTH_CONNECT)) return
    // Once per process; a second call only says "already initialized".
    Wearables.initialize(this).fold(
      onSuccess = { wearablesReady = true },
      onFailure = { error, _ ->
        Log.w("StudyLensGlasses", "initialize: ${error.description}")
        wearablesReady = error == WearablesError.ALREADY_INITIALIZED
      },
    )
  }

  // Glasses permissions are asked through the Meta AI app (mwdat's contract), one at a time.
  private var glassesAnswer: CompletableDeferred<Boolean>? = null
  private val askGlassesPermission =
    registerForActivityResult(Wearables.RequestPermissionContract()) { result ->
      glassesAnswer?.complete(result.getOrNull() == PermissionStatus.Granted)
    }

  private val glassesHost = object : GlassesHost {
    override fun startRegistration() = Wearables.startRegistration(this@MainActivity)

    override suspend fun requestPermission(permission: Permission): Boolean {
      val answer = CompletableDeferred<Boolean>()
      glassesAnswer = answer
      askGlassesPermission.launch(permission)
      return answer.await()
    }

    override fun openGlassesAppUpdate(): String? =
      Wearables.openDATGlassesAppUpdate(this@MainActivity).fold(
        onSuccess = { null },
        onFailure = { error, _ -> error.description },
      )

    override fun openFirmwareUpdate(): String? =
      Wearables.openFirmwareUpdate(this@MainActivity).fold(
        onSuccess = { null },
        onFailure = { error, _ -> error.description },
      )

    override val ready: Boolean
      get() {
        initializeWearables()  // Bluetooth may have been allowed in the settings since launch
        return wearablesReady
      }
  }

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    // Live runs the whole time the app is open: keep the screen on so the camera never stops.
    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    initializeWearables()  // now if Bluetooth is already allowed, else when the student allows it
    viewModel.glassesHost = glassesHost
    granted = REQUIRED.all(::isGranted)
    if (!PERMISSIONS.all(::isGranted)) askPermissions.launch(PERMISSIONS)
    setContent {
      if (granted) MainScreen(viewModel) else PermissionScreen { askPermissions.launch(PERMISSIONS) }
    }
  }

  private fun isGranted(permission: String) =
    ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED

  override fun onDestroy() {
    if (viewModel.glassesHost === glassesHost) viewModel.glassesHost = null
    super.onDestroy()
  }

  companion object {
    private val REQUIRED = listOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
    // Bluetooth reaches the glasses (Android 12+ asks for it at run time); the phone works without it.
    private val PERMISSIONS = arrayOf(
      Manifest.permission.CAMERA,
      Manifest.permission.RECORD_AUDIO,
      Manifest.permission.BLUETOOTH_CONNECT,
    )
  }
}
