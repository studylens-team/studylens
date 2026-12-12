package com.studylens.app.ui

import androidx.camera.view.PreviewView
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import com.studylens.app.Mode
import com.studylens.app.MainViewModel
import com.studylens.app.UiState
import com.studylens.app.source.SourceKind

@Composable
fun MainScreen(vm: MainViewModel) {
  val state by vm.state.collectAsState()
  var showSettings by remember { mutableStateOf(false) }
  var showCourse by remember { mutableStateOf(false) }

  MaterialTheme(colorScheme = darkColorScheme()) {
    Surface(Modifier.fillMaxSize(), color = Color(0xFF101418)) {
      Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
          Text("StudyLens", fontSize = 22.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
          SourceKind.entries.forEach { kind ->
            FilterChip(
              selected = state.source == kind,
              onClick = { vm.selectSource(kind) },
              label = { Text(if (kind == SourceKind.PHONE) "Téléphone" else "Lunettes") },
              modifier = Modifier.padding(start = 6.dp),
            )
          }
          TextButton(onClick = { showCourse = true }) { Text("Cours") }
          TextButton(onClick = { showSettings = true }) { Text("Réglages") }
        }

        Box(Modifier.fillMaxWidth().weight(1f).clip(RoundedCornerShape(16.dp))) {
          CameraPreview(vm, Modifier.fillMaxSize())
          if (state.source == SourceKind.GLASSES) GlassesPreview(vm, Modifier.fillMaxSize())
          state.caption?.let { caption ->
            // For the demo video: the tutor's rule at work, over the camera view.
            Text(
              caption, color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center,
              modifier = Modifier.align(Alignment.BottomCenter).padding(12.dp)
                .clip(RoundedCornerShape(8.dp)).background(Color(0xB8000000)).padding(horizontal = 12.dp, vertical = 8.dp),
            )
          }
        }

        if (!state.live) {  // in live mode the tutor picks check, hint or exercise from what the student says
          Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Mode.entries.forEach { mode ->
              FilterChip(selected = state.mode == mode, onClick = { vm.selectMode(mode) }, label = { Text(mode.label) })
            }
          }
        }

        ReplyCard(state)

        // DRAFT: live mode toggle. Push-to-talk stays as the fallback when live is off.
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
          FilterChip(selected = state.live, onClick = vm::toggleLive, label = { Text(if (state.live) "Live activé" else "Démarrer le Live") })
          FilterChip(selected = state.recordingMode, onClick = vm::toggleRecordingMode, label = { Text("Mode enreg.") })
          if (state.live) {
            // The live camera is often too blurry to read; a sharp photo always works (contracts/live.json `photo`).
            Button(
              onClick = vm::sendSharpPhoto,
              colors = if (state.photoRequested) ButtonDefaults.buttonColors(containerColor = Color(0xFFD97706))
              else ButtonDefaults.buttonColors(),
            ) { Text(if (state.photoRequested) "Photo nette demandée" else "Photo nette") }
          }
        }
        if (state.live) Text("Le tuteur regarde ta feuille en continu et parle dès qu'il voit une erreur. Tu peux aussi lui parler.", fontSize = 13.sp, color = Color(0xFF9FB3C8))

        if (!state.live) HoldToTalk(state, vm::onPressStart, vm::onPressEnd)
      }
    }

    if (showCourse) {
      CourseDialog(state, onDismiss = { showCourse = false }) { title, text, withPhoto ->
        vm.sendCourse(title, text, withPhoto)
        showCourse = false
      }
    }

    if (showSettings) {
      SettingsDialog(state, onDismiss = { showSettings = false }) { url, student ->
        vm.saveSettings(url, student)
        showSettings = false
      }
    }
  }
}

@Composable
private fun CameraPreview(vm: MainViewModel, modifier: Modifier) {
  val owner = LocalLifecycleOwner.current
  AndroidView(
    modifier = modifier.background(Color.Black),
    factory = { ctx ->
      PreviewView(ctx).apply {
        scaleType = PreviewView.ScaleType.FILL_CENTER
        vm.bindCamera(owner, this)
      }
    },
  )
}

/** The glasses don't feed the phone's preview: show their latest frame and their state instead. */
@Composable
private fun GlassesPreview(vm: MainViewModel, modifier: Modifier) {
  val frame by vm.glassesPreview.collectAsState()
  val status by vm.glassesStatus.collectAsState()
  Box(modifier.background(Color.Black)) {
    frame?.let {
      Image(it.asImageBitmap(), contentDescription = "What the glasses see", Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
    }
    Text(status, fontSize = 12.sp, color = Color.White, modifier = Modifier.align(Alignment.BottomStart).padding(8.dp))
  }
}

@Composable
private fun ReplyCard(state: UiState) {
  Column(
    Modifier.fillMaxWidth().height(170.dp).clip(RoundedCornerShape(12.dp))
      .background(Color(0xFF1B2229)).padding(12.dp).verticalScroll(rememberScrollState()),
    verticalArrangement = Arrangement.spacedBy(6.dp),
  ) {
    if (state.status.isNotEmpty()) Text(state.status, color = Color(0xFF9FB3C8), fontSize = 14.sp)
    val reply = state.reply ?: return@Column
    Text(reply.replyText, fontSize = 18.sp)
    val detected = listOfNotNull(
      reply.concept?.let { "Notion : $it" },
      reply.mistake?.let { "Erreur : $it" },
      reply.step?.let { "Étape : $it" },
    )
    if (detected.isNotEmpty()) Text(detected.joinToString("  ·  "), color = Color(0xFFF2C14E), fontSize = 13.sp)
    if (reply.transcript.isNotEmpty()) Text("Tu as dit : ${reply.transcript}", color = Color(0xFF9FB3C8), fontSize = 13.sp)
    state.replyMs?.let { Text("Réponse en %.1f s".format(it / 1000.0), color = Color(0xFF6B7C8F), fontSize = 12.sp) }
  }
}

@Composable
private fun HoldToTalk(state: UiState, onStart: () -> Unit, onEnd: () -> Unit) {
  val start by rememberUpdatedState(onStart)
  val end by rememberUpdatedState(onEnd)
  val label = when {
    state.recording -> "Relâche pour envoyer"
    state.busy -> "Je réfléchis…"
    else -> "Maintiens pour parler"
  }
  val color = when {
    state.recording -> Color(0xFFE5484D)
    state.busy -> Color(0xFF3A4550)
    else -> Color(0xFF2F80ED)
  }
  Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
    Box(
      Modifier.size(132.dp).clip(CircleShape).background(color).pointerInput(Unit) {
        detectTapGestures(onPress = {
          start()
          try {
            tryAwaitRelease()
          } finally {
            end()
          }
        })
      },
      contentAlignment = Alignment.Center,
    ) {
      Text(label, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center, modifier = Modifier.padding(12.dp))
    }
  }
}

@Composable
private fun SettingsDialog(state: UiState, onDismiss: () -> Unit, onSave: (String, String) -> Unit) {
  var url by remember { mutableStateOf(state.baseUrl) }
  var student by remember { mutableStateOf(state.studentId) }
  AlertDialog(
    onDismissRequest = onDismiss,
    title = { Text("Settings") },
    text = {
      Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        OutlinedTextField(url, { url = it }, label = { Text("Laptop address, e.g. 192.168.1.20:8000") }, singleLine = true)
        OutlinedTextField(student, { student = it }, label = { Text("Student id") }, singleLine = true)
        Text(
          when (state.mocks) {
            true -> "Backend reachable, demo mode."
            false -> "Backend reachable."
            null -> "Backend not reached yet."
          },
          fontSize = 13.sp,
        )
      }
    },
    confirmButton = { Button(onClick = { onSave(url, student) }) { Text("Save") } },
    dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
  )
}

/** The teacher's course (contracts/courses.json): paste it, or point the camera at the page. */
@Composable
private fun CourseDialog(state: UiState, onDismiss: () -> Unit, onSend: (String, String, Boolean) -> Unit) {
  var title by remember { mutableStateOf("") }
  var text by remember { mutableStateOf("") }
  AlertDialog(
    onDismissRequest = onDismiss,
    title = { Text("Teacher's course") },
    text = {
      Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("The tutor follows your teacher's method. Paste the course, or point the camera at the course page and take a photo.", fontSize = 13.sp)
        OutlinedTextField(title, { title = it }, label = { Text("Title, e.g. Equations") }, singleLine = true)
        OutlinedTextField(text, { text = it }, label = { Text("Course text (optional)") }, minLines = 3, maxLines = 6)
      }
    },
    confirmButton = {
      Button(onClick = { onSend(title, text, false) }, enabled = text.isNotBlank() && !state.sendingCourse) { Text("Send text") }
    },
    dismissButton = {
      Row {
        TextButton(onClick = { onSend(title, text, true) }, enabled = !state.sendingCourse) { Text("Photo of the course") }
        TextButton(onClick = onDismiss) { Text("Cancel") }
      }
    },
  )
}

@Composable
fun PermissionScreen(onAsk: () -> Unit) {
  MaterialTheme(colorScheme = darkColorScheme()) {
    Surface(Modifier.fillMaxSize(), color = Color(0xFF101418)) {
      Column(
        Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally,
      ) {
        Text("StudyLens a besoin de la caméra pour voir ta feuille et du micro pour t'entendre.", textAlign = TextAlign.Center)
        Spacer(Modifier.height(16.dp))
        Button(onClick = onAsk) { Text("Autoriser la caméra et le micro") }
      }
    }
  }
}
