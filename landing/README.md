# HausPulse landing page

Run from this directory with Node 26 and npm.

```sh
npm ci
npm run dev
```

For a production preview run `npm run build` then `npm run preview -- --port 4217`.
Open http://localhost:4217/ and follow How it works. Explore the expandable workflow, technical request and AI diagrams at /how-it-works/#workflow, #technical and #ai. Return to the demo and sort the five messages into hot water and lift incidents. Generate and approve the German draft, then undo the last link to verify the approval clears. The guided exercise uses fixed answers. No model or API requests are made.

With the repository's Python environment and Chrome installed, run `../.venv/bin/python check.py` from this folder while the preview is running.

## Static hosting

Build from `landing` with `npm ci && npm run build`. The output directory is `dist` relative to this folder. Serve its contents at the domain root, preserving `how-it-works/index.html`. Only the generated files are needed on the host. No API, secrets or runtime server are required.

Both routes include prerendered HTML. JavaScript enables the interactive example and mobile menu. All demo state stays in the current page and resets on reload. The examples mirror F01–F05 in the repository fixtures.

## Landing video

Choose **Watch 30s video** on the overview. The silent animation follows F01–F05 through manual review, local approval and resolution after a fictional repair. Expand **Video description** for the text version. Escape or Close video stops playback. With JavaScript disabled the link opens the MP4 directly.

The build uses the checked-in `public/hauspulse.mp4`. To edit the animation, change `film/story.html`. After npm ci, run `../.venv/bin/python film/render.py` from this directory with Chrome, Playwright and FFmpeg with libx264 installed, then rebuild.
