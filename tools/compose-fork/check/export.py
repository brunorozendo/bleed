#!/usr/bin/env python3
"""Export every top-level frame of a .bleed file's first page as Compose, and render each with Bleed.

Writes lib/src/main/kotlin/<Name>.kt, build/bleed/<Name>.png (Bleed's own 2x render),
lib/src/test/kotlin/RenderTest.kt (one test per frame) and build/names.json.
"""
import json, math, os, re, glob, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get('BLEED_BIN') or os.path.join(HERE, '../../../target/blood-design')


def rpc(path, cmd, params):
    p = subprocess.run([BIN, '--file', path, 'exec', cmd, '-'], input=json.dumps(params), capture_output=True, text=True)
    r = json.loads(p.stdout)
    if not r.get('ok'): sys.exit('%s: %s' % (cmd, r.get('error')))
    return r['result']


def main():
    if len(sys.argv) != 2: sys.exit('usage: export.py <file.bleed>')
    path = os.path.abspath(sys.argv[1])
    os.chdir(HERE)
    os.makedirs('lib/src/main/kotlin', exist_ok=True); os.makedirs('build/bleed', exist_ok=True)
    for f in glob.glob('lib/src/main/kotlin/*.kt') + glob.glob('build/bleed/*.png'): os.remove(f)
    page = rpc(path, 'tree.get', {'depth': 1})
    names, tests = {}, []
    for n in page.get('children', []):
        if n.get('kind') not in ('frame', 'instance', 'component') or n.get('visible') is False: continue
        r = rpc(path, 'export.code', {'id': n['id'], 'lang': 'compose'})
        code = r['code']
        fn = re.search(r'^fun (\w+)\(', code, re.M).group(1)
        if fn in names:
            print('skipped %s: a second frame named %s' % (n['id'], fn)); continue
        open('lib/src/main/kotlin/%s.kt' % fn, 'w').write(code)
        out = subprocess.run([BIN, '--file', path, 'render', '--node', n['id'], '--scale', '2', '--renderer', 'browser', '-o', 'build/bleed/%s.png' % fn], capture_output=True, text=True)
        if out.returncode != 0: sys.exit('bleed render: ' + out.stderr.strip()[:300])
        parts = re.split(r'^@Composable$', code, flags=re.M)[1:]
        names[fn] = {'id': n['id'], 'layer': n.get('name'), 'w': n['w'], 'h': n['h'], 'warnings': len(r['warnings'])}
        # The device is taller than the board: Robolectric's window keeps room for the system bars.
        tests.append('    @Test @Config(qualifiers = "w%ddp-h%ddp-xhdpi") fun %s() = shot("%s") { %s() }' % (
            math.ceil(n['w']), math.ceil(n['h']) + 120, fn[0].lower() + fn[1:], fn, fn))
        print('%-34s %5d lines  %3d composables  longest %4d lines  %d warnings' % (fn, len(code.splitlines()), len(parts) - 1, max(len(p.splitlines()) for p in parts), len(r['warnings'])))
    if not names: sys.exit('no top-level frame on the first page')
    json.dump(names, open('build/names.json', 'w'), indent=1)
    open('lib/src/test/kotlin/RenderTest.kt', 'w').write(TEMPLATE.replace('// TESTS', '\n'.join(tests)))


TEMPLATE = '''// Written by export.py: one test per exported frame.
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws each exported frame at 2 px per dp, so it sits beside Bleed's own 2x render. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35])
class RenderTest {
    @get:Rule val rule = createComposeRule()

    private fun shot(name: String, content: @Composable () -> Unit) {
        // Inside the theme, as in an app: material3 then gives Text its default style, which the export
        // has to stand up to.
        rule.setContent { MaterialTheme(content = content) }
        rule.onRoot().captureRoboImage("build/renders/$name.png")
    }

// TESTS
}
'''

if __name__ == '__main__':
    main()
