// After tsc: the files it does not emit, which the compiled package still needs.
import { copyFileSync } from "node:fs";

const here = new URL("..", import.meta.url).pathname;
copyFileSync(`${here}src/styles.css`, `${here}dist/styles.css`);
// client.d.ts imports its types from ./schema
copyFileSync(`${here}src/api/schema.d.ts`, `${here}dist/api/schema.d.ts`);
