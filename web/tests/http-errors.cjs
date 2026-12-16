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

test("a partial panel starts with valid populations and the latest available year", async () => {
  const browser = await chromium.launch(process.env.CHROMIUM ? {
    executablePath: process.env.CHROMIUM,
  } : {});
  try {
    for (const scenario of [
      { countries: [{ code: "FRA", name: "France" }, { code: "DEU", name: "Germany" }],
        years: [2020, 2018, 2019], expected: { left: "FRA", right: "DEU", year: "2020" } },
      { countries: [{ code: "USA", name: "United States" }], years: [2017],
        expected: { left: "USA", right: "USA", year: "2017" } },
      { countries: [], years: [], expected: null },
    ]) {
      const origin = "http://127.0.0.1:4175";
      const page = await browser.newPage();
      const comparisons = [];
      try {
        await page.route("**/*", async route => {
          const url = new URL(route.request().url());
          if (url.origin !== origin) return route.abort();
          if (url.pathname === "/api/catalogue") return route.fulfill({ json: {
            countries: scenario.countries, years: scenario.years, cause_countries: [], error_models: [],
          } });
          if (url.pathname === "/api/compare") {
            comparisons.push(Object.fromEntries(url.searchParams));
            return route.fulfill({ status: 400, json: { error: "Comparison fixture reached." } });
          }
          const assets = {
            "/": ["index.html", "text/html"], "/app.js": ["dist/app.js", "text/javascript"],
            "/style.css": ["style.css", "text/css"],
          };
          const asset = assets[url.pathname];
          if (!asset) return route.fulfill({ status: 404 });
          return route.fulfill({ body: await readFile(join(root, asset[0])), contentType: asset[1] });
        });
        await page.goto(origin);
        const expected = scenario.expected ? "Comparison fixture reached."
          : "No historical populations or years are available in this panel.";
        await page.waitForFunction(text => document.querySelector("#notice")?.textContent === text, expected);
        if (scenario.expected) {
          assert.equal(comparisons.length, 1);
          for (const [key, value] of Object.entries(scenario.expected)) assert.equal(comparisons[0][key], value);
        } else assert.deepEqual(comparisons, []);
      } finally { await page.close(); }
    }
  } finally { await browser.close(); }
});
