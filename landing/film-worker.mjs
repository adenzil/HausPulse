export default {
  async fetch(request, env) {
    const range = request.headers.get("Range");
    const match = range?.match(/^bytes=(\d*)-(\d*)$/i);
    const headers = new Headers(request.headers);
    headers.delete("Range");
    headers.delete("If-Range");
    const asset = await env.ASSETS.fetch(new Request(request, { headers }));
    if (asset.status !== 200 || new URL(request.url).pathname !== "/hauspulse.mp4") {
      return asset;
    }

    const responseHeaders = new Headers(asset.headers);
    responseHeaders.set("Accept-Ranges", "bytes");
    const validator = request.headers.get("If-Range");
    const fullResponse = () => new Response(asset.body, { headers: responseHeaders });
    if (
      request.method !== "GET" ||
      !match ||
      (!match[1] && !match[2]) ||
      (validator && validator !== asset.headers.get("ETag") &&
        validator !== asset.headers.get("Last-Modified"))
    ) {
      return fullResponse();
    }

    const bytes = await asset.arrayBuffer();
    const size = bytes.byteLength;
    const start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]));
    const end = match[1] && match[2] ? Math.min(Number(match[2]), size - 1) : size - 1;
    if (start > end) {
      return new Response(null, {
        status: 416,
        headers: { "Content-Range": `bytes */${size}` },
      });
    }

    responseHeaders.set("Content-Range", `bytes ${start}-${end}/${size}`);
    responseHeaders.set("Content-Length", String(end - start + 1));
    return new Response(bytes.slice(start, end + 1), { status: 206, headers: responseHeaders });
  },
};
