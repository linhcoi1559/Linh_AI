export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith("/bot") && !url.pathname.startsWith("/file/bot")) {
      return new Response("Forbidden", { status: 403 });
    }
    const target = new URL("https://api.telegram.org" + url.pathname + url.search);
    const headers = new Headers(request.headers);
    headers.set("Host", "api.telegram.org");
    return fetch(target.toString(), {
      method: request.method,
      headers,
      body: request.method === "GET" || request.method === "HEAD" ? undefined : request.body,
    });
  },
};
