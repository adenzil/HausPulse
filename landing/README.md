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

Choose **Watch the film** on the overview. The 74-second dramatization uses live-action stock footage, animated storage and semantic-matching sequences, and real HausPulse screens recorded with F01–F05. The capture uses the open-weight voyage-4-nano model over loopback and real Atlas Local vector search. The app's optional hosted configuration uses voyage-4-lite. The German work order comes from a template filled with confirmed evidence. The film includes English narration from Descript and selectable captions. Expand **Video description** for the text version. Escape or Close video stops playback and resets the film. With JavaScript disabled the link opens the MP4 directly.

The site build uses the checked-in MP4 and WebVTT track. To regenerate them, run the disposable Atlas Local container and Ollama on loopback. The capture uses five fictional reports in a dedicated database and removes that database on exit. Ollama 0.40.7 or newer supports the official GGUF weights. [Voyage 4 Nano GGUF](https://huggingface.co/MongoDB/voyage-4-nano-GGUF)

```sh
docker run --rm -d --name hauspulse-film-atlas -p 127.0.0.1:27019:27017 mongodb/mongodb-atlas-local@sha256:23db2d006b786e51d1d290f99ab68421ad3c2fe99e16423d08414f9da2008ece
# Run in a separate terminal and leave it running during capture.
OLLAMA_HOST=127.0.0.1:11451 ollama serve
```

```sh
OLLAMA_HOST=127.0.0.1:11451 ollama pull hf.co/MongoDB/voyage-4-nano-GGUF:Q8_0
npm --prefix apps/web run build
npm --prefix landing ci
# Wait for the Atlas container to be healthy before recording.
PYTHONPATH=apps/api:. uv run --frozen python landing/film/capture.py
```

Save the eight licensed clips as `.local/film/clips/<name>.mp4`.

| Name | Footage page | Source MP4 |
|---|---|---|
| `building` | [Clouds behind an apartment building](https://mixkit.co/free-stock-video/clouds-behind-an-apartment-building-254/) | [1080p](https://assets.mixkit.co/videos/254/254-1080.mp4) |
| `shower` | [Running showerhead by Pixabay](https://www.pexels.com/video/close-up-of-a-running-showerhead-854690/) | [1080p](https://videos.pexels.com/video-files/854690/854690-hd_1920_1080_30fps.mp4) |
| `woman3` | [Woman on the sofa by Ivan S](https://www.pexels.com/video/woman-sitting-on-the-sofa-while-browsing-on-her-phone-7670124/) | [1080p](https://videos.pexels.com/video-files/7670124/7670124-hd_1920_1080_25fps.mp4) |
| `man` | [A guy texting on his smartphone](https://mixkit.co/free-stock-video/a-guy-texting-on-his-smartphone-269/) | [1080p](https://assets.mixkit.co/videos/269/269-1080.mp4) |
| `woman` | [Woman texting in her living room](https://mixkit.co/free-stock-video/woman-sitting-in-her-living-room-texting-on-her-cell-49923/) | [1080p](https://assets.mixkit.co/videos/49923/49923-1080.mp4) |
| `man2` | [Man typing by KATRIN BOLOVTSOVA](https://www.pexels.com/video/man-typing-on-a-cellphone-4052876/) | [1080p](https://videos.pexels.com/video-files/4052876/4052876-hd_1920_1080_25fps.mp4) |
| `lift` | [Stairwell with an elevator](https://mixkit.co/free-stock-video/stairwell-with-cement-walls-and-an-elevator-3093/) | [1080p](https://assets.mixkit.co/videos/3093/3093-1080.mp4) |
| `woman2` | [Woman typing by Kampus Production](https://www.pexels.com/video/woman-lying-on-sofa-while-typing-on-mobile-phone-7554327/) | [1080p](https://videos.pexels.com/video-files/7554327/7554327-hd_1920_1080_25fps.mp4) |

Footage comes from the Mixkit Stock Video Free License and the Pexels License. [Mixkit licence](https://mixkit.co/license/) · [Pexels licence](https://www.pexels.com/license/)

Edit motion and shot timing in `film/story.js`. Rendering requires Chrome and FFmpeg with libx264. Export the 62-second narration master from Descript as an audio file. The script aligns its 14 clips to the picture and retimes its transcript in `film/narration.srt`. The picture only needs rendering again after a visual edit.

```sh
uv run --frozen python landing/film/render.py
uv run --frozen python landing/film/audio.py --voiceover /path/to/descript-narration.wav
uv run --frozen python landing/film/render.py --audio .local/film/descript-aligned.wav
npm --prefix landing run build
```

## Deploy to Cloudflare Workers

The landing site uses the `hauspulse-landing` Worker on the account’s `workers.dev` subdomain. With the Cloudflare CLI authenticated, run `npm ci` and `npm run deploy` from this folder. The deploy script packages the static files in `dist` and the film handler, which serves byte-range requests for the MP4. Cloudflare serves the other assets directly.

Run the browser checks against the deployment with `../.venv/bin/python check.py https://hauspulse-landing.alistercabralde.workers.dev/` from this folder.
