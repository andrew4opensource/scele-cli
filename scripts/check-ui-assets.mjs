import { existsSync } from "node:fs";

if (!existsSync(new URL("../src/scele/ui/static/index.html", import.meta.url))) {
  console.error("The web UI is not built. Run `make ui` before packing.");
  process.exit(1);
}
