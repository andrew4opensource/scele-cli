# scele web UI

The frontend for `scele ui`: a Next.js static export served by `src/scele/ui/`.

```bash
make ui
```

builds it into `src/scele/ui/static/`. For a development loop against the fake SCELE:

```bash
python tests/fake_moodle.py --port 8765
```

```bash
SCELE_BASE_URL=http://127.0.0.1:8765 SCELE_CONFIG_DIR=/tmp/scele-fake scele ui --foreground
```

`src/components/reactbits/` holds components from [React Bits](https://reactbits.dev) under
their own licence (`LICENSE.md` in that folder); `src/components/ui/` is shadcn/ui.
