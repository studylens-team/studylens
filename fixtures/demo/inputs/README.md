# fixtures/demo/inputs/

Placeholders for the real sample inputs, to add at 9:00 on Dec 12:

- `photo.jpg`: a photo of the handwritten work in `../vision.json` (f(x) = x^2 * sin(x), wrong step 2).
- `question.m4a`: a few seconds of the question in `../stt.json`.

Keep them small and free of faces or names. They are what the app or a test sends to `POST /ask` with `USE_MOCKS=1`.
