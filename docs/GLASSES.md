# Ray-Ban Meta glasses in live mode

The Live screen can use the glasses as its camera, and their microphone when they stream it.
It works like the phone camera: about one frame per second goes to `WS /live`, and "Sharp photo"
takes a real photo with the glasses. The phone shows what the glasses see.

**Status:** written on branch `app-glasses-live` (on top of #25) against the real classes of the Meta
Wearables Device Access Toolkit 1.1.1 from Maven Central. `GlassesSource.kt` type-checks against
those classes. Nothing has been built in Android Studio or tried on the glasses yet.

## What you need

- An Android phone with the **Meta AI** app, signed in, with the glasses paired and up to date.
- A **Meta developer account**: sign in at the Wearables Developer Center
  (wearables.developer.meta.com) and accept the **Meta Wearables Developer Terms**. Only you can
  accept them, on your own account.
- Android Studio, and the phone in developer mode with USB debugging, as for #25.

## Steps

1. **Pick how the app identifies itself to the Meta AI app.**
   - *Developer Mode (quickest):* turn on Developer Mode for the glasses in the Meta AI app (Meta's
     setup guide shows where). Leave the ids out: the build uses `0` and `0`.
   - *With ids:* if the organisers' glasses token is an application id and a client token from the
     Wearables Developer Center, put them in `app/local.properties`:
     ```
     mwdat.application_id=YOUR_APPLICATION_ID
     mwdat.client_token=YOUR_CLIENT_TOKEN
     ```
     `local.properties` is in `.gitignore`. Never commit these values, and never paste them in Slack.
   - *Server address:* `python scripts/start_demo.py` on the laptop prints a line like
     `studylens.server_url=http://192.168.x.y:8000`. Put it in `app/local.properties` before Build,
     so the app starts pointed at the laptop (it can still be changed in the app's Settings).
2. **Build and run.** Open `app/` in Android Studio on branch `app-glasses-live`, Sync, then Run.
   Gradle downloads `com.meta.wearable:mwdat-core` and `mwdat-camera` 1.1.1 from Maven Central.
   No GitHub token is needed.
3. **Connect the glasses.** In the app, tap **Glasses**:
   - the first time, the Meta AI app opens: approve StudyLens, then come back;
   - allow the glasses' **camera** (needed) and **microphone** (optional) when asked;
   - the preview shows what the glasses see, with their state at the bottom
     ("Glasses: streaming").
4. **Live.** Tap **Live**, look at the sheet, and talk.
   - If the glasses stream their mic, the tutor hears the glasses.
   - If not, after 2 seconds the app says "Glasses mic not available: using the phone's mic."
     Use headphones then, so the phone's mic doesn't hear the tutor.
   - **Sharp photo** takes a photo with the glasses. If that fails, it sends the latest video frame.
5. **Recording the demo video.** Record the phone's screen (the glasses' view, the reply text) while
   the tutor speaks. Captions appear over the view for 6 seconds each, so the jury sees the rules at
   work: "Hint 1 of 3, no answer given", "Method error: ...", "Steps in after a silence. ...",
   "Camera too blurry: the tutor asks for one sharp photo".
   - The glasses' view on the phone is now the full video stream (15 fps), so it looks smooth on film;
     the tutor still gets about one frame a second.
   - Turn on **Rec mode** before filming: the tutor's voice then plays as media sound, which Android's
     screen recorder captures (it skips voice-call sound). Pick "media sound" in the recorder, and use
     headphones, so the phone's mic doesn't hear the tutor. The demo story is in `DEMO.md` (the equation 3(x − 4) + 2 = 5x − 6).

## What changed in the app

- `source/GlassesSource.kt` handles the whole glasses connection:
  - it opens a session (`Wearables.createSession(AutoDeviceSelector())`);
  - once that session is `STARTED`, it adds the camera at 720 × 1280 and 7 fps, with the mic as
    PCM 48 kHz mono, or without the mic if the glasses refuse it;
  - it keeps the latest frame, converts it from I420 to JPEG for `grabJpeg`, and down-samples the
    mic to 24 kHz for `/live`.
- `MainActivity.kt` initialises the toolkit and asks the Meta AI app for registration and the
  glasses' permissions. It also asks Android for `BLUETOOTH_CONNECT`.
- `MainViewModel.kt`:
  - tapping Glasses runs registration and the permissions first;
  - in live mode with Glasses, it uses the glasses' mic and falls back to the phone's mic.
- `MainScreen.kt` shows the glasses' view and state in place of the phone camera.
- Gradle and manifest changes:
  - `mwdat-core` and `mwdat-camera` 1.1.1;
  - `APPLICATION_ID` and `CLIENT_TOKEN` meta-data, filled from `local.properties`;
  - the Bluetooth permissions;
  - a `studylens://` link, so the Meta AI app can come back to StudyLens.

The server needs no change: the glasses send the same `frame`, `audio` and `photo` messages as the
phone (`contracts/live.json`).

## If something goes wrong

| What you see | What to try |
|---|---|
| Gradle: Kotlin metadata or stdlib version error | The toolkit is built with Kotlin 2.2. Set `kotlin = "2.2.20"` in `gradle/libs.versions.toml`. |
| Logcat `MetaWearablesConfig: Failed to read metadata from manifest: ...APPLICATION_ID` (and `CLIENT_TOKEN`) | Expected in Developer Mode: the ids are `0`, and the toolkit logs this line every time. It is not why the camera doesn't start. Read the status line on the glasses preview, or filter Logcat on `StudyLensGlasses`. |
| "Lunettes : pas de session (...)" | The glasses are on, out of the case, connected in the Meta AI app, and Developer Mode is on for them. |
| "Lunettes : StudyLens n'est pas encore autorisé" | Registration wasn't finished. Turn on Developer Mode in Meta AI, approve StudyLens, then tap Lunettes again. |
| "Your glasses need an update. Go to App Connections page in Meta AI to update" / "l'app du toolkit sur les lunettes doit être mise à jour" | Not the firmware: the toolkit's own app on the glasses is out of date. The app now opens Meta AI on that page by itself. In Meta AI: the glasses' settings > App Connections, update it there (glasses charged above 10%, in range, Meta AI open), reboot the glasses, then tap Lunettes again. Logcat `StudyLensGlasses` also prints `device: ... firmware=... compatibility=...`. |
| "Lunettes : caméra refusée" | Allow the camera for StudyLens in the Meta AI app. |
| The preview has wrong colours (blue faces) | In `frameToBitmap`, swap the V and U lines. The toolkit's decoder is set to I420, which this code assumes. |
| No glasses audio | That's fine: the phone's mic is used. Use headphones. |
| The glasses get warm or the stream stops | Lower `VideoQuality.HIGH` to `MEDIUM` in `GlassesSource.kt`. |

Phone mode is unchanged: tap **Phone** to go back to the phone camera.
