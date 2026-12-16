// Runs the shipped `ui/shade.js` rule under Node for `test_web_shade.py`: reads cases as JSON on
// stdin, [[scrollTop, clientHeight, scrollHeight], ...], prints the state of each as JSON.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const { shadeOf } = await import(pathToFileURL(join(process.argv[2], 'js', 'ui', 'shade.js')).href);
const cases = JSON.parse(readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(([top, height, length]) => shadeOf(top, height, length))));
