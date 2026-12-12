# app/

StudyLens phone app (Android). It follows the "Start on Phone" mode of vision-claw-codex, changed
to push-to-talk: hold the button and ask, release, and the app sends a photo of the page and the
recording to `POST /ask`, then speaks the tutor's reply.

## What it does

- Live preview from the back camera (CameraX).
- **Hold to talk:** pressing starts the recorder (AAC in `.m4a`, as `contracts/ask.json` expects).
  Releasing takes a photo, stops the recorder and posts `photo`, `audio`, `student_id`,
  `session_id` and `mode` to `/ask`.
- Mode chips: Hint, Check my work, Exercise.
- Plays `reply_audio_url`. When `/health` says `mocks: true`, the demo mp3 is silent, so the app
  reads `reply_text` aloud with the phone's own voice. It does the same if the audio won't play.
- Shows the reply, what was detected (concept, mistake, step) and the transcript.
- Settings: the laptop's address and the student id, saved on the phone.
- **Phone / Glasses switch:** frame sources sit behind one interface (`source/FrameSource.kt`).
  Glasses use the Meta Wearables toolkit (not built yet), see below.

## Run it

1. On the laptop, from the repo root, load the demo student's earlier mistake once with
   `python scripts/seed_demo.py`, then start the backend on the Wi-Fi interface:
   `uvicorn backend.main:app --host 0.0.0.0 --port 8000` (add `USE_MOCKS=1` for the demo data).
   The app's default student id is `s1`, the student the seed loads.
2. Find the laptop's IP (`ipconfig` on Windows, `ip addr` on Linux, `ipconfig getifaddr en0` on Mac).
3. Open the `app/` folder in Android Studio, let it sync Gradle, plug in the phone (Android 12 or
   newer, developer mode and USB debugging on) and press Run.
4. Allow the camera and microphone. In **Settings**, enter `LAPTOP_IP:8000`. The line at the
   bottom of the dialog says whether the backend answered.

Phone and laptop must be on the same Wi-Fi. Plain HTTP is allowed by
`res/xml/network_security_config.xml`, so no certificate is needed.

## Live mode (DRAFT, for Adam's side to take over)

A **Live** chip under the camera turns on the Gemini Live style mode from `contracts/live.json`
(server side: PR #24). The mic stays open (`audio/PcmMic.kt`, PCM 16-bit 24 kHz from the
voice-call source, which cancels echo), the app sends a frame about once a second, and the tutor
answers when the student stops talking (`live/LiveClient.kt`, OkHttp WebSocket to `/live`). Its
voice streams through `audio/PcmPlayer.kt`, which goes quiet at once on `speech_started`. In
demo mode the server sends text only and the phone reads it aloud. Mode chips and the hold
button are hidden while live is on; turning it off brings push-to-talk back.

**Sharp photo (contracts/live.json `photo`):** live frames are small (960 px) and often too blurry
to read. When the server sends `photo_request`, the **Sharp photo** button next to the Live chip
turns orange; tapping it (any time) sends one 3000 px photo. The tutor reads it and live carries on.

**Teacher's course (contracts/courses.json):** the **Course** button at the top opens a dialog: paste
the course and tap **Send text**, or point the camera at the course page and tap **Photo of the
course**. It posts to `POST /courses/upload`; the tutor follows the latest course in live mode.

Not done yet: not built or run (no Android SDK here). In demo mode the phone's own voice may
be picked up by the mic, so use headphones until that's handled.

## Glasses

`source/GlassesSource.kt` streams the Ray-Ban Meta glasses through the Meta Wearables Device Access
Toolkit (`mwdat-core` and `mwdat-camera` 1.1.1, from Maven Central). In live mode it sends about one
frame a second, takes the sharp photo with the glasses, and uses their mic when they stream it (the
phone's mic otherwise). Setup (Meta developer terms, Developer Mode or ids in `local.properties`,
registration in the Meta AI app) and what is untested: `docs/GLASSES.md`.

This code is written for StudyLens; it copies no files from the vision-claw-codex sample.

## Status

- Built in Android Studio and run on a real phone (Infinix X6817, Android 12) on Dec 12 at 07:45,
  against the laptop backend in demo mode: Hint, Check my work and Exercise all worked.
- The Gradle wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`) is in the repo and
  downloads Gradle 8.9 on first use.
- Under each reply the app shows how long it took, from releasing the button to the reply arriving.
- Not tried yet: real mode (needs the OpenAI key) and the glasses (not built yet, see `docs/GLASSES.md`).

Owner: Adam's side.
