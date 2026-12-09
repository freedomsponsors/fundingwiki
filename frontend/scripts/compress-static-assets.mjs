import { readdir, readFile, readFile as readText, stat, writeFile, writeFile as writeText } from 'node:fs/promises';
import { gzip } from 'node:zlib';
import { promisify } from 'node:util';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const gzipAsync = promisify(gzip);
const scriptDirectory = path.dirname(fileURLToPath(import.meta.url));
const outputDirectory = path.resolve(scriptDirectory, '../../statfiles/static/vue');
const compressibleExtensions = new Set(['.css', '.html', '.js', '.json', '.svg', '.txt', '.xml']);

async function visit(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const file = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      await visit(file);
      continue;
    }
    if (!entry.isFile() || !compressibleExtensions.has(path.extname(entry.name))) continue;

    const original = await readFile(file);
    const compressed = await gzipAsync(original, { level: 9 });
    if (compressed.length < original.length) {
      await writeFile(`${file}.gz`, compressed);
      const ratio = ((1 - compressed.length / original.length) * 100).toFixed(1);
      console.log(`${path.relative(outputDirectory, file)}: ${original.length} -> ${compressed.length} bytes (${ratio}% smaller)`);
    }
  }
}

if (!(await stat(outputDirectory)).isDirectory()) {
  throw new Error(`Static output directory not found: ${outputDirectory}`);
}

const htmlPath = path.join(outputDirectory, 'index.html');
let html = await readText(htmlPath, 'utf8');
html = html.replace(
  /<link rel="stylesheet" crossorigin href="([^"]+\.css)">/,
  '<link rel="preload" as="style" data-core-styles href="$1" crossorigin>',
);
await writeText(htmlPath, html);

await visit(outputDirectory);
