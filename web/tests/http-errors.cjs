const assert = require("node:assert/strict");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const { join } = require("node:path");
const { test } = require("node:test");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");

const root = join(__dirname, "..");
const scenarios = [
  [502, "text/html", "<h1>Upstream unavailable</h1>", "HTTP 502 while loading /api/catalogue."],
  [400, "application/json", '{"error":"Catalog data unavailable"}', "Catalog data unavailable"],
  [200, "text/html", "<h1>Unexpected response</h1>", "Invalid response from /api/catalogue."],
];

test("dashboard explains document responses and preserves API error messages", async () => {
  const files = {
    "/": ["text/html", join(root, "index.html")],
    "/app.js": ["text/javascript", join(root, "dist", "app.js")],
    "/style.css": ["text/css", join(root, "style.css")],
  };
  const browser = await chromium.launch(process.env.CHROMIUM ? {
    executablePath: process.env.CHROMIUM,
  } : {});
  try {
    for (const [code, type, payload, expected] of scenarios) {
      const server = createServer(async (request, response) => {
        const pathname = new URL(request.url, "http://localhost").pathname;
        if (pathname === "/api/catalogue") return response.writeHead(code, { "Content-Type": type }).end(payload);
        if (!(pathname in files)) return response.writeHead(404).end();
        const [mime, filename] = files[pathname];
        response.writeHead(200, { "Content-Type": mime }).end(await readFile(filename));
      });
      await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
      const page = await browser.newPage();
      try {
        await page.route("**/*", route => new URL(route.request().url()).hostname === "127.0.0.1"
          ? route.continue() : route.abort());
        await page.goto("http://127.0.0.1:" + server.address().port);
        await page.waitForFunction(() => document.querySelector("#notice")?.textContent.trim());
        assert.equal(await page.locator("#notice").innerText(), expected);
      } finally {
        await page.close();
        server.closeAllConnections();
        await new Promise(resolve => server.close(resolve));
      }
    }
  } finally {
    await browser.close();
  }
});
