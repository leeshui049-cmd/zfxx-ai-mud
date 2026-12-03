'use strict';
// Static candidates only: LPC code, macros and runtime modifications are not executed.
const fs = require('node:fs');
function decode(bytes) {
  for (const encoding of ['utf-8', 'gb18030']) {
    try { return { text: new TextDecoder(encoding, { fatal: true }).decode(bytes), encoding }; }
    catch (error) { if (!(error instanceof TypeError)) throw error; }
  }
  throw new Error('Unsupported source encoding');
}
// Mask comments, quoted strings, and LPC @HEREDOC bodies for finding calls.
// This is deliberately not a full LPC parser.
function views(source) {
  const clean = source.split('');
  const mask = source.split('');
  const blank = (a, b, both) => { for (let j = a; j < b; j++) if (source[j] !== '\n' && source[j] !== '\r') { mask[j] = ' '; if (both) clean[j] = ' '; } };
  let i = 0;
  while (i < source.length) {
    const start = i;
    if (source.startsWith('//', i)) { i = source.indexOf('\n', i); if (i < 0) i = source.length; blank(start, i, true); }
    else if (source.startsWith('/*', i)) { const end = source.indexOf('*/', i + 2); i = end < 0 ? source.length : end + 2; blank(start, i, true); }
    else if (source[i] === '"' || source[i] === "'") {
      const quote = source[i++]; while (i < source.length) { if (source[i] === '\\') { i += 2; continue; } if (source[i++] === quote) break; } blank(start, i, false);
    } else if (source[i] === '@' && /^@[A-Za-z_]\w*\s*\r?\n/.test(source.slice(i))) {
      const m = source.slice(i).match(/^@([A-Za-z_]\w*)\s*\r?\n/); const rest = source.slice(i + m[0].length); const end = rest.match(new RegExp('^' + m[1] + '\\s*(?=[),;])', 'm'));
      i = end ? i + m[0].length + end.index + end[0].length : source.length; blank(start, i, false);
    } else i++;
  }
  return { clean: clean.join(''), mask: mask.join('') };
}
function findSet(source, name, tail) {
  const { clean, mask } = views(source);
  const re = /\bset\s*\(/g; let match;
  while ((match = re.exec(mask))) {
    const candidate = clean.slice(match.index).match(new RegExp('^set\\s*\\(\\s*"' + name + '"\\s*,\\s*' + tail));
    if (candidate) return candidate;
  }
  return null;
}
function findExits(source) {
  const { clean, mask } = views(source);
  const calls = /\bset\s*\(/g; let call;
  while ((call = calls.exec(mask))) {
    const prefix = clean.slice(call.index).match(/^set\s*\(\s*"exits"\s*,\s*\(\s*\[/);
    if (!prefix) continue;
    const start = call.index + prefix[0].length; let depth = 1;
    for (let i = start; i < mask.length; i++) {
      if (mask[i] === '[') depth++;
      else if (mask[i] === ']' && --depth === 0) {
        if (/^\s*\)\s*\)/.test(mask.slice(i + 1))) return [null, clean.slice(start, i)];
        break;
      }
    }
  }
  return null;
}
function inspect(source) {
  const short = findSet(source, 'short', '"([^"\\r\\n]*)"\\s*\\)');
  const block = findExits(source);
  const exits = [];
  const unresolved = [];
  if (block) {
    let inComment = false;
    for (const original of block[1].split(/\r?\n/)) {
      let line = original.trim();
      if (inComment) { const end = line.indexOf('*/'); if (end < 0) continue; line = line.slice(end + 2).trim(); inComment = false; }
      if (line.startsWith('/*')) { const end = line.indexOf('*/', 2); if (end < 0) { inComment = true; continue; } line = line.slice(end + 2).trim(); }
      if (!line || line.startsWith('//')) continue;
      const match = line.match(/^"([a-z]+)"\s*:\s*(__DIR__)?"([^"\\]*)"\s*,?\s*(?:\/\/.*)?$/);
      if (match && (match[2] || match[3].startsWith('/'))) exits.push({ direction: match[1], target: match[3], relativeToRoom: !!match[2] });
      else unresolved.push(line);
    }
  }
  return { short: short ? short[1] : null, exitsFound: !!block, exits, unresolved, evidence: 'static candidates; runtime behavior not verified' };
}
if (require.main === module) {
  if (process.argv.length !== 3) { console.error('Usage: node room_static.js SOURCE.c'); process.exitCode = 2; }
  else { const decoded = decode(fs.readFileSync(process.argv[2])); console.log(JSON.stringify({ encoding: decoded.encoding, ...inspect(decoded.text) }, null, 2)); }
}
module.exports = { decode, inspect };
