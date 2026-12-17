export function GET() {
  return new Response('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" rx="8" fill="#101110"/><path d="M5 29 20 4l15 25H5Zm7-12 8 19 8-19H12Z" fill="none" stroke="#C6F432" stroke-width="2"/></svg>', {
    headers: {"Content-Type": "image/svg+xml", "Cache-Control": "public, max-age=86400"},
  });
}
