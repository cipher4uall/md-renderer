#!/usr/bin/env node
/**
 * render_diagrams.js — Render Mermaid diagrams to SVG and PNG via Puppeteer.
 *
 * Input: JSON via stdin:
 *   {
 *     "diagrams": [
 *       { "id": "diag_0", "code": "graph TD; A-->B", "format": "svg+png" }
 *     ],
 *     "outputDir": "/path/to/tmp",
 *     "theme": "navy"
 *   }
 *
 * Output: JSON via stdout:
 *   {
 *     "results": [
 *       { "id": "diag_0", "svg": "<svg>...</svg>", "pngPath": "/path/to/diag_0.png", "error": null }
 *     ]
 *   }
 *
 * A single Puppeteer session renders ALL diagrams — one browser launch, multiple renders.
 * Mermaid.js is loaded from CDN (with local fallback message if offline).
 */

const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

// Theme color mapping for Mermaid
const THEME_COLORS = {
  navy:    { primary: '#1f3864', secondary: '#c09b37', bg: '#ffffff', text: '#2e2e2e' },
  mist:    { primary: '#2b4a5c', secondary: '#5b8e9e', bg: '#ffffff', text: '#2e2e2e' },
  sage:    { primary: '#4a6b4a', secondary: '#8fa987', bg: '#ffffff', text: '#2e2e2e' },
  lavender:{ primary: '#5b3e75', secondary: '#9b7fb8', bg: '#ffffff', text: '#2e2e2e' },
  coral:   { primary: '#c44d3e', secondary: '#e8896a', bg: '#ffffff', text: '#2e2e2e' },
};

async function main() {
  // Read input from stdin
  let inputChunks = [];
  for await (const chunk of process.stdin) {
    inputChunks.push(chunk);
  }
  const inputStr = Buffer.concat(inputChunks).toString('utf-8');
  const input = JSON.parse(inputStr);

  const { diagrams, outputDir, theme = 'navy' } = input;
  const colors = THEME_COLORS[theme] || THEME_COLORS.navy;

  // Ensure output directory exists
  fs.mkdirSync(outputDir, { recursive: true });

  // Launch browser
  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-gpu'],
  });

  const results = [];

  try {
    const page = await browser.newPage();

    // Set a generous viewport for rendering
    await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 2 });

    // Load Mermaid from CDN
    await page.setContent(`
      <!DOCTYPE html>
      <html>
      <head>
        <script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
      </head>
      <body>
        <div id="container"></div>
      </body>
      </html>
    `);

    // Wait for Mermaid to load
    await page.waitForFunction(() => typeof mermaid !== 'undefined' && mermaid.initialize, { timeout: 15000 });

    // Initialize Mermaid with theme colors
    await page.evaluate((colors) => {
      mermaid.initialize({
        startOnLoad: false,
        theme: 'base',
        themeVariables: {
          primaryColor: colors.primary,
          primaryTextColor: '#ffffff',
          primaryBorderColor: colors.primary,
          lineColor: colors.secondary,
          secondaryColor: colors.secondary,
          tertiaryColor: '#f0f0f0',
          background: colors.bg,
          mainBkg: colors.primary,
          secondBkg: colors.secondary,
          fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Arial, sans-serif',
          fontSize: '14px',
        },
        flowchart: { curve: 'basis', useMaxWidth: true },
        sequence: { useMaxWidth: true },
        gantt: { useMaxWidth: true },
      });
    }, colors);

    // Render each diagram
    for (const diag of diagrams) {
      try {
        const { id, code, format = 'svg+png' } = diag;

        // Render diagram in the page
        const svg = await page.evaluate(async (id, code) => {
          const container = document.getElementById('container');
          container.innerHTML = '';

          // Create a unique render ID
          const renderId = `mermaid-${id}`;

          // Use Mermaid's render API (v11)
          const { svg: svgStr } = await mermaid.render(renderId, code);
          return svgStr;
        }, id, code);

        let pngPath = null;

        // Render PNG if requested
        if (format.includes('png')) {
          // Inject the SVG into the page and screenshot it
          const svgPath = path.join(outputDir, `${id}.svg`);
          fs.writeFileSync(svgPath, svg);

          // Set the SVG as page content for screenshot
          await page.setContent(`
            <!DOCTYPE html>
            <html>
            <head>
              <style>
                body { margin: 0; padding: 0; background: white; }
                #svg-container { display: inline-block; }
              </style>
            </head>
            <body>
              <div id="svg-container">${svg}</div>
            </body>
            </html>
          `);

          // Wait for SVG to render
          await page.waitForSelector('#svg-container svg', { timeout: 5000 });

          // Get the SVG element's bounding box
          const bbox = await page.evaluate(() => {
            const svg = document.querySelector('#svg-container svg');
            if (!svg) return null;
            const rect = svg.getBoundingClientRect();
            return { width: Math.ceil(rect.width), height: Math.ceil(rect.height) };
          });

          if (bbox && bbox.width > 0 && bbox.height > 0) {
            // Set viewport to SVG dimensions (with padding)
            const padding = 20;
            await page.setViewport({
              width: bbox.width + padding * 2,
              height: bbox.height + padding * 2,
              deviceScaleFactor: 2,
            });

            // Screenshot the SVG element
            const svgElement = await page.$('#svg-container svg');
            pngPath = path.join(outputDir, `${id}.png`);
            await svgElement.screenshot({
              path: pngPath,
              omitBackground: false,
            });
          }

          // Re-setup page for next diagram (re-load Mermaid)
          if (diagrams.indexOf(diag) < diagrams.length - 1) {
            await page.setContent(`
              <!DOCTYPE html>
              <html>
              <head>
                <script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
              </head>
              <body><div id="container"></div></body>
              </html>
            `);
            await page.waitForFunction(() => typeof mermaid !== 'undefined' && mermaid.initialize, { timeout: 15000 });
            await page.evaluate((colors) => {
              mermaid.initialize({
                startOnLoad: false,
                theme: 'base',
                themeVariables: {
                  primaryColor: colors.primary,
                  primaryTextColor: '#ffffff',
                  primaryBorderColor: colors.primary,
                  lineColor: colors.secondary,
                  secondaryColor: colors.secondary,
                  tertiaryColor: '#f0f0f0',
                  background: colors.bg,
                  mainBkg: colors.primary,
                  secondBkg: colors.secondary,
                  fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Arial, sans-serif',
                  fontSize: '14px',
                },
                flowchart: { curve: 'basis', useMaxWidth: true },
                sequence: { useMaxWidth: true },
                gantt: { useMaxWidth: true },
              });
            }, colors);
            await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 2 });
          }
        }

        results.push({ id, svg, pngPath, error: null });

      } catch (err) {
        results.push({ id: diag.id, svg: null, pngPath: null, error: err.message });
      }
    }

  } finally {
    await browser.close();
  }

  // Output results as JSON
  process.stdout.write(JSON.stringify({ results }));
}

main().catch(err => {
  process.stderr.write(`Fatal error: ${err.message}\n`);
  process.stdout.write(JSON.stringify({ results: [], error: err.message }));
  process.exit(1);
});