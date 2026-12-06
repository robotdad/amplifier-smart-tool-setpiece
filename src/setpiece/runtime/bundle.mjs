// Deterministic single-file HTML bundler for Setpiece projects.
// Usage: node bundle.mjs <projectDir> <outputHtml> [esbuildPath]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);

function loadEsbuild(explicitPath, projectDir) {
  const candidates = [
    explicitPath,
    process.env.SETPIECE_ESBUILD_PATH,
    path.join(projectDir, 'node_modules', 'esbuild'),
    '/home/robotdad/Work/smart-tools/.work/cinematic-take2/vendor/node_modules/esbuild',
    '/home/robotdad/.local/lib/node_modules/esbuild',
    'esbuild',
  ].filter(Boolean);
  for (const c of candidates) {
    try {
      return require(c);
    } catch {
      // try next candidate
    }
  }
  throw new Error('Could not locate esbuild. Install esbuild in the project node_modules or globally.');
}

function findEntry(srcDir) {
  for (const name of ['main.js', 'main.ts', 'index.js', 'index.ts']) {
    const p = path.join(srcDir, name);
    if (fs.existsSync(p)) return p;
  }
  return null;
}

function findTemplate(projectDir, srcDir) {
  for (const p of [
    path.join(srcDir, 'template.html'),
    path.join(srcDir, 'index.html'),
    path.join(projectDir, 'index.html'),
  ]) {
    if (fs.existsSync(p)) return p;
  }
  return null;
}

function mimeForPath(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  return (
    {
      '.webp': 'image/webp',
      '.png': 'image/png',
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.svg': 'image/svg+xml',
      '.mp3': 'audio/mpeg',
      '.wav': 'audio/wav',
      '.ogg': 'audio/ogg',
      '.woff2': 'font/woff2',
    }[ext] || 'application/octet-stream'
  );
}

function inlineAssets(html, templateDir, projectDir) {
  // Inline local <link rel="stylesheet" href="..."> and strip bundled entry scripts so standalone HTML has zero CORS/file errors.
  let out = html.replace(/<link\s+[^>]*rel=["']stylesheet["'][^>]*href=["']([^"']+)["'][^>]*>/gi, (m, href) => {
    if (/^https?:\/\//i.test(href) || href.startsWith('data:')) return m;
    if (/(?:^|\/)styles\.css$/i.test(href)) return '';
    const abs = path.resolve(templateDir, href);
    if (!fs.existsSync(abs)) return m;
    return `<style>\n${fs.readFileSync(abs, 'utf-8')}\n</style>`;
  });
  // Strip local <script ... src="...main.js|index.js"> since esbuild injects the bundled JS directly.
  out = out.replace(
    /<script\s+[^>]*src=["'](?:\.?\/)?(?:src\/)?(?:main|index)\.[jt]s["'][^>]*>\s*<\/script>/gi,
    '',
  );
  // Inline local relative asset paths in img/source src attributes as data URIs for zero-CORS file:// loading.
  out = out.replace(/(<(?:img|source)\s+[^>]*src=["'])([^"']+)(["'][^>]*>)/gi, (m, pre, src, post) => {
    if (/^https?:\/\//i.test(src) || src.startsWith('data:')) return m;
    const candidates = [path.resolve(templateDir, src), path.resolve(projectDir, src)];
    const found = candidates.find((p) => fs.existsSync(p) && fs.statSync(p).isFile());
    if (!found) return m;
    const b64 = fs.readFileSync(found).toString('base64');
    return `${pre}data:${mimeForPath(found)};base64,${b64}${post}`;
  });
  return out;
}

async function main() {
  const [projectDirArg, outputHtmlArg, explicitEsbuild] = process.argv.slice(2);
  if (!projectDirArg || !outputHtmlArg) {
    console.error('Usage: node bundle.mjs <projectDir> <outputHtml> [esbuildPath]');
    process.exit(2);
  }
  const projectDir = path.resolve(projectDirArg);
  const outputHtml = path.resolve(outputHtmlArg);
  const srcDir = path.join(projectDir, 'src');

  // If a project provides its own standalone HTML with no src/ entry, copy/verify it directly.
  const entry = fs.existsSync(srcDir) ? findEntry(srcDir) : null;
  const templatePath = findTemplate(projectDir, srcDir);

  if (!entry) {
    if (!templatePath) {
      throw new Error(`No src/main.js (or index.js) and no template HTML found under ${projectDir}`);
    }
    const raw = inlineAssets(fs.readFileSync(templatePath, 'utf-8'), path.dirname(templatePath), projectDir);
    fs.mkdirSync(path.dirname(outputHtml), { recursive: true });
    fs.writeFileSync(outputHtml, raw, 'utf-8');
    console.log(JSON.stringify({ ok: true, mode: 'static-template', output: outputHtml, bytes: Buffer.byteLength(raw) }));
    return;
  }

  const esbuild = loadEsbuild(explicitEsbuild, projectDir);
  const nodePaths = [
    path.join(projectDir, 'node_modules'),
    '/home/robotdad/Work/smart-tools/.work/cinematic-take2/vendor/node_modules',
    '/home/robotdad/.local/lib/node_modules',
  ].filter((p) => fs.existsSync(p));

  const built = await esbuild.build({
    entryPoints: [entry],
    bundle: true,
    format: 'iife',
    target: ['es2022'],
    minify: true,
    write: false,
    nodePaths,
    loader: {
      '.webp': 'dataurl',
      '.png': 'dataurl',
      '.jpg': 'dataurl',
      '.jpeg': 'dataurl',
      '.svg': 'dataurl',
      '.woff2': 'dataurl',
      '.otf': 'dataurl',
      '.ttf': 'dataurl',
      '.mp3': 'dataurl',
      '.wav': 'dataurl',
      '.ogg': 'dataurl',
      '.glsl': 'text',
      '.frag': 'text',
      '.vert': 'text',
    },
  });

  const jsCode = built.outputFiles[0].text;
  let cssCode = '';
  const cssPath = path.join(srcDir, 'styles.css');
  if (fs.existsSync(cssPath)) {
    cssCode = fs.readFileSync(cssPath, 'utf-8');
  }

  let html;
  if (templatePath) {
    html = inlineAssets(fs.readFileSync(templatePath, 'utf-8'), path.dirname(templatePath), projectDir);
    if (html.includes('/*__SETPIECE_CSS__*/')) {
      html = html.replace('/*__SETPIECE_CSS__*/', () => cssCode);
    } else if (cssCode && !html.includes(cssCode.slice(0, 64))) {
      html = html.replace('</head>', () => `<style>\n${cssCode}\n</style>\n</head>`);
    }
    if (html.includes('/*__SETPIECE_JS__*/')) {
      html = html.replace('/*__SETPIECE_JS__*/', () => jsCode);
    } else {
      html = html.replace('</body>', () => `<script>\n${jsCode}\n</script>\n</body>`);
    }
  } else {
    html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Setpiece</title>
<style>
${cssCode}
</style>
</head>
<body>
<div id="app"></div>
<script>
${jsCode}
</script>
</body>
</html>
`;
  }

  fs.mkdirSync(path.dirname(outputHtml), { recursive: true });
  fs.writeFileSync(outputHtml, html, 'utf-8');
  console.log(JSON.stringify({ ok: true, mode: 'esbuild', output: outputHtml, bytes: Buffer.byteLength(html) }));
}

main().catch((err) => {
  console.error(err.stack || err.message || String(err));
  process.exit(1);
});
