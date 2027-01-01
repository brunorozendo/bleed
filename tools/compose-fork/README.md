# Compose export (local fork)

This clone adds Jetpack Compose to Bleed's code export: a **Compose** tab in Inspect › Code, beside
SwiftUI, and `compose` as a language of `export.code` (`android` and `kotlin` are aliases). Upstream
takes no pull requests (CONTRIBUTING.md), so the change lives in this fork.

## What it writes

One Kotlin file per layer: a `@Composable` for the layer and its visible subtree, and a `@Preview` at the
layer's size, so Android Studio draws it without a device.

| Design | Compose |
|---|---|
| Auto layout, horizontal / vertical / wrap | `Row` / `Column` / `FlowRow`, gap and alignment as `Arrangement` and `Alignment` |
| Free frame, group | `Box`, children by `Modifier.offset` |
| Fixed, hug, fill | `size` / nothing / `weight(1f)` on the main axis, `fillMax…` on the cross axis |
| Fill inside a stack that hugs | the size the layer has, or `IntrinsicSize` on the stack (as Bleed's own layout resolves it) |
| Minimum and maximum size | `widthIn`, `heightIn` |
| Fill, stroke, radius, shadow, blur, opacity, rotation | `background`, `border`, `RoundedCornerShape`, `shadow`, `blur`, `alpha`, `rotate` |
| Scrolling frame | `verticalScroll` / `horizontalScroll` |
| Text | material3 `Text`: size in sp, weight, line height, tracking, horizontal and vertical alignment, decoration, max lines, a truncating box |
| Text with no tracking or line height of its own | `letterSpacing = 0.sp`, and the theme's style with its line height taken out: inside `MaterialTheme` a `Text` otherwise gets 0.5 sp of tracking and lines of 24 sp |
| Vector, boolean, polygon, star | `Canvas` with a `Path` in dp, drawn under `scale(density)` |
| A colour bound to a variable | the literal, with the variable's name in a comment: `Color(0xFFFAF1E6) /* color/surface */` |
| A frame with 12 layers or more | its own `private` composable; two frames that read the same share one |

The last row is not only for reading. `Row`, `Column` and `Box` are inline, so a whole screen in one
function passes the JVM's 64 KB limit for a method and does not compile.

## What it does not write

- The app's own theme or components. Colours and sizes are literals; a project that forbids literals
  (a lint, a guard test) swaps each for its token, which the comment names.
- Images: an image fill is left out, with a warning.
- Shader, noise, angular and diamond fills: written as their solid colour, with a warning.
- Grid tracks: a grid becomes rows of equal columns, with a warning.
- A child placed by x/y inside an auto-layout frame: it is written in flow, with a warning.
- Rich-text spans: the text takes its first style.
- Fonts other than Roboto: the file says which family to add under `res/font`.
- A drop shadow is Compose's elevation shadow: its blur and offset follow the elevation, not the design's values.

## Where the code is

| File | Change |
|---|---|
| `pkg/codec/codegen_compose.blood` | the emitter and its three tests |
| `pkg/codec/codegen.blood` | the `compose` case of the dispatcher; `compose` in the truncation test |
| `apps/editor/msg.blood`, `update.blood`, `view_right.blood`, `commands.blood` | `CodeLang.Compose`, its tab, Kotlin keywords in the highlighter |
| `apps/desktop/bleed/view_right.blood` | the tabs flow into rows by measured width (three rows at 240 pt), so no label is cut |
| `pkg/agent/rpc.blood`, `mcp_bridge.blood` | `compose` in the `export.code` schema |

## Build on Linux

The build scripts expect a Mac; on Linux they run in a container. `Containerfile` here is the builder
stage of the repo's `Dockerfile` plus what the desktop app links.

```sh
podman build -t bleed-dev -f tools/compose-fork/Containerfile tools/compose-fork
run() { podman run --rm --security-opt label=disable -v "$PWD":/src -v bleed-cache:/root/.cache bleed-dev bash -lc "cd /src && $*"; }

run ./scripts/b pkg fetch
run BD_BUILD_TIMEOUT=1500 ./scripts/b test codec -k gen_code        # the emitter's tests, about 1 min
run BD_BUILD_TIMEOUT=3000 ./scripts/build.sh --server-only --dev    # target/blood-design: the CLI, about 1–4 min
run BD_BUILD_TIMEOUT=7200 ./scripts/package-desktop.sh linux        # target/desktop/Bleed.AppDir
```

Mount the clone without `:Z`: two containers with `:Z` on one directory take it from each other, and the
first build fails with "Permission denied".

The editor package's own tests do not link in this container (`clang: unknown argument:
'--allow-undefined'`), so the assertion added to `apps/editor/update.blood` type-checks but has not run.

## The sample

`sample/compose-sample.bleed` is the proof file: six boards of a made-up app, with no real product's design
in them, that between them use every row of the table above.

| Board | What it exercises |
|---|---|
| Screen | a whole screen: top bar, gradient card, scrolling list, button with a shadow, bottom navigation; its list and navigation become their own composables |
| Layout | row alignments, fill against fixed, a centered column, wrap, a divider as tall as a hugging row, a minimum width |
| Paint | solid and gradient fills, corner radii, circle and oval, strokes, shadow, opacity |
| Type | sizes, weights, italic, decorations, upper case, alignment, one-line and two-line truncation, a label centered in a box, a natural line height |
| Vectors | filled and stroked paths, an even-odd ring, polygon, star, arc |
| Free | layers placed by x and y, overlapping, one past the board's edge |

`sample/build.py` rebuilds the file through the `bleed` CLI (about 30 s; it needs `BLEED_CHROME`, because text
is measured with the real font).

## Check the output

`check/run.sh <file.bleed>` exports every top-level frame of the file's first page, compiles the Kotlin
(Kotlin 2.0.21, Compose BOM 2024.12.01), draws each composable inside `MaterialTheme` on the JVM with
Robolectric, and puts it beside Bleed's own render in `check/build/compare/`.

```sh
ANDROID_HOME=~/tools/android-sdk JAVA17_HOME=~/tools/temurin-17 \
BLEED_CHROME=~/.cache/ms-playwright/chromium-1228/chrome-linux64/chrome \
tools/compose-fork/check/run.sh tools/compose-fork/sample/compose-sample.bleed
```

It prints two numbers per frame, both the share of pixels that differ by more than 48 of 255:

- **exact**: pixel on pixel. Text alone puts a few percent here, because the browser that draws for Bleed and
  Android space the same font's glyphs a fraction of a dp apart. The Type board reads about 6 %.
- **moved**: a pixel counts only when nothing like it is within 1.5 dp in the other picture, so it is a layer
  in another place, of another size or colour, or missing. The check fails above 1 %. Shifting a whole board
  by 2 dp reads 1.0 to 1.4 %.

One misplaced small layer stays under either limit: look at the side-by-side pictures too.

The desktop app draws its own window to a file, with no display:

```sh
target/desktop/Bleed.AppDir/AppRun --open tools/compose-fork/sample/compose-sample.bleed --capture out.png \
  --size 1500x950 --dpr 1 --do "select Screen; mode code; click 1363,277"   # the click is on the Compose tab
```

`check/tab-check.mjs <base url> <out.png>` opens the web editor (`target/desktop/bleed serve --dist dist`),
selects a layer and clicks the Compose tab; it needs `PLAYWRIGHT_CORE` and `BLEED_CHROME`.

## Keeping up with upstream

`git fetch upstream && git rebase upstream/main` (`upstream` is anomalyco/bleed), then the tests and the builds
above. The places that can
conflict are the `CodeLang` enum and the two tab loops; the emitter is its own file.
