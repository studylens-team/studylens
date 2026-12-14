package com.studylens.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import com.studylens.app.ui.MainScreen
import com.studylens.app.ui.PermissionScreen

class MainActivity : ComponentActivity() {
  private val viewModel: MainViewModel by viewModels()
  private var granted by mutableStateOf(false)

  private val askPermissions =
    registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
      granted = result.values.all { it }
    }

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    granted = PERMISSIONS.all { ContextCompat.checkSelfPermission(this, it) == PackageManager.PERMISSION_GRANTED }
    if (!granted) askPermissions.launch(PERMISSIONS)
    setContent {
      if (granted) MainScreen(viewModel) else PermissionScreen { askPermissions.launch(PERMISSIONS) }
    }
  }

  companion object {
    private val PERMISSIONS = arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
  }
}
