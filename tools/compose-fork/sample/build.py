#!/usr/bin/env python3
"""Builds compose-sample.bleed: six generic boards that between them use everything the Compose export
writes. No real product's design is in it, so the file and its renders can be shown anywhere.

usage: BLEED_CHROME=<chromium> build.py [out.bleed]      (BLEED_BIN names the bleed CLI; default `bleed`)
"""
import json, os, select, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BLEED = os.environ.get('BLEED_BIN', 'bleed')
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, 'compose-sample.bleed')
FONT = 'Roboto'

TOKENS = {
    'color/surface': '#F4F6FA', 'color/card': '#FFFFFF', 'color/primary': '#3457D5', 'color/on-primary': '#FFFFFF',
    'color/text': '#1B1F2A', 'color/muted': '#687086', 'color/outline': '#D5DAE5', 'color/accent': '#F2994A',
    'color/success': '#2E9E6B', 'color/tile': '#E9EDF5',
}
T = {k.split('/')[1]: v for k, v in TOKENS.items()}


def rpc(cmd, params=None):
    p = subprocess.run([BLEED, '--file', OUT, 'exec', cmd, '-'], input=json.dumps(params or {}), capture_output=True, text=True)
    try: r = json.loads(p.stdout)
    except ValueError: sys.exit('%s: %s %s' % (cmd, p.stdout[:300], p.stderr[:300]))
    if not r.get('ok'): sys.exit('%s %s -> %s' % (cmd, json.dumps(params)[:300], r.get('error')))
    return r['result']


def bind(node, prop, color):
    """Binds the property to the token that holds this colour, where one does."""
    for name, value in TOKENS.items():
        if value.lower() == str(color).lower():
            rpc('token.bind', {'id': node, 'prop': prop, 'token': name}); return


def size(node, w=None, h=None, **limits):
    p = {'id': node}
    if w: p['w'] = w
    if h: p['h'] = h
    p.update(limits)
    if len(p) > 1: rpc('layout.set_sizing', p)


def frame(parent, name, w=100, h=100, mode=None, gap=0, pad=0, main='start', cross='start', sw=None, sh=None, fill=None,
          radius=None, stroke=None, clip=None, x=None, y=None, cross_gap=None, **limits):
    p = {'kind': 'frame', 'parent': parent, 'name': name, 'w': w, 'h': h}
    if x is not None: p['x'], p['y'] = x, y
    if fill: p['fill'] = fill
    if clip is not None: p['clip'] = clip
    if mode:
        pad4 = [pad] * 4 if isinstance(pad, (int, float)) else ([pad[0], pad[1]] * 2 if len(pad) == 2 else list(pad))
        p['layout'] = {'mode': mode, 'gap': gap, 'pad': pad4, 'align_main': main, 'align_cross': cross}
        if cross_gap is not None: p['layout']['cross_gap'] = cross_gap
    node = rpc('node.create', p)['id']
    if fill and isinstance(fill, str): bind(node, 'fill', fill)
    if radius is not None:
        rpc('node.set_radii', {'id': node, 'radius': radius} if isinstance(radius, (int, float)) else
            {'id': node, 'tl': radius[0], 'tr': radius[1], 'br': radius[2], 'bl': radius[3]})
    if stroke: outline(node, *stroke)
    size(node, sw or 'fixed', sh or 'fixed', **limits)
    return node


def outline(node, color, weight=1, **kw):
    rpc('style.set_stroke', dict({'id': node, 'color': color, 'weight': weight, 'align': 'inside'}, **kw))
    bind(node, 'stroke', color)


def shape(parent, kind, name, w, h, fill=None, x=None, y=None, sw=None, sh=None, radius=None, **extra):
    p = dict({'kind': kind, 'parent': parent, 'name': name, 'w': w, 'h': h}, **extra)
    if x is not None: p['x'], p['y'] = x, y
    if fill: p['fill'] = fill
    node = rpc('node.create', p)['id']
    if isinstance(fill, dict): rpc('style.set_fill', {'id': node, 'fill': fill})
    elif fill: bind(node, 'fill', fill)
    if radius is not None:
        rpc('node.set_radii', {'id': node, 'radius': radius} if isinstance(radius, (int, float)) else
            {'id': node, 'tl': radius[0], 'tr': radius[1], 'br': radius[2], 'bl': radius[3]})
    size(node, sw, sh)
    return node


def text(parent, name, content, px=14, weight=400, color=T['text'], sw=None, w=None, h=None, x=None, y=None, **style):
    p = {'kind': 'text', 'parent': parent, 'name': name, 'text': content, 'font_family': FONT, 'font_size': px, 'font_weight': weight, 'fill': color}
    if x is not None: p['x'], p['y'] = x, y
    node = rpc('node.create', p)['id']
    bind(node, 'text_color', color)
    resize = style.pop('auto_resize', 'height' if (sw == 'fill' or w) else 'width_and_height')
    lh = style.pop('line_height', round(px * 1.35))   # 'auto' leaves the font's own line height
    rpc('text.style', dict({'id': node, 'auto_resize': resize}, **({} if lh == 'auto' else {'line_height': lh}), **style))
    if w or h: rpc('node.update', dict({'id': node}, **({'w': w} if w else {}), **({'h': h} if h else {})))
    if sw: size(node, sw)
    return node


def icon(parent, name, d, color=T['text'], box=24, stroke=None, **extra):
    """A 24-unit icon: a free frame with the path inside. Created without x and y, the vector lands where
    its path is drawn in the box; with them, the path's own offset would be added a second time."""
    f = frame(parent, name, box, box, clip=False)
    v = rpc('node.create', dict({'kind': 'vector', 'parent': f, 'name': 'glyph', 'd': d}, **({} if stroke else {'fill': color}), **extra))['id']
    if stroke:
        rpc('style.set_stroke', {'id': v, 'color': color, 'weight': stroke, 'align': 'center', 'cap': 'round', 'join': 'round'})
        bind(v, 'stroke', color)
    else:
        bind(v, 'fill', color)
    return f


HOME = 'M3 11 L12 3 L21 11 V21 H14 V14 H10 V21 H3 Z'
LIST = 'M4 5 H20 V7 H4 Z M4 11 H20 V13 H4 Z M4 17 H20 V19 H4 Z'
USER = 'M12 4 C14.2 4 16 5.8 16 8 C16 10.2 14.2 12 12 12 C9.8 12 8 10.2 8 8 C8 5.8 9.8 4 12 4 Z M4 20 C4 16.5 8 14 12 14 C16 14 20 16.5 20 20 Z'
PLUS = 'M11 5 H13 V11 H19 V13 H13 V19 H11 V13 H5 V11 H11 Z'
CHECK = 'M5 12 L10 17 L19 7'
WAVE = 'M3 12 Q7.5 2 12 12 Q16.5 22 21 12'
RING = 'M12 3 C17 3 21 7 21 12 C21 17 17 21 12 21 C7 21 3 17 3 12 C3 7 7 3 12 3 Z M12 8 C9.8 8 8 9.8 8 12 C8 14.2 9.8 16 12 16 C14.2 16 16 14.2 16 12 C16 9.8 14.2 8 12 8 Z'


def board(page, name, x, w, h, **kw):
    """A top-level frame. One with a layout is as tall as its content, unless it says otherwise."""
    return frame(page, name, w, h, x=x, y=0, **dict({'sh': 'hug'} if kw.get('mode') else {}, **kw))


def label(parent, content):
    return text(parent, 'Label', content, 11, 700, T['muted'], letter_spacing=0.6, text_case='upper')


def tile(parent, name, w=40, h=40, fill=T['primary'], **kw):
    return shape(parent, 'rect', name, w, h, fill, radius=8, **kw)


def demo(parent, name, mode='horizontal', **kw):
    return frame(parent, name, 100, 56, mode, fill=T['tile'], radius=10, sw='fill', sh='hug', **dict({'gap': 8, 'pad': 8}, **kw))


# ---- 1. Screen: what a real screen is made of -------------------------------------------------------

def screen(page, x):
    b = board(page, 'Screen', x, 360, 720, mode='vertical', fill=T['surface'], sh='fixed')
    bar = frame(b, 'Top bar', 360, 56, 'horizontal', pad=[0, 16, 0, 16], main='space-between', cross='center', sw='fill')
    text(bar, 'Title', 'Today', 22, 700)
    av = frame(bar, 'Avatar', 36, 36, 'horizontal', main='center', cross='center', fill=T['primary'], radius=18)
    text(av, 'Initials', 'AL', 13, 600, T['on-primary'])

    wrap = frame(b, 'Summary', 360, 100, 'vertical', pad=[8, 16, 8, 16], sw='fill', sh='hug')
    card = frame(wrap, 'Summary card', 328, 100, 'vertical', gap=10, pad=16, radius=16, sw='fill', sh='hug')
    rpc('style.set_fill', {'id': card, 'fill': {'kind': 'linear', 'angle_deg': 90, 'stops': [{'pos': 0, 'color': '#3457D5'}, {'pos': 1, 'color': '#7A4BE0'}]}})
    text(card, 'Count', '3 of 5 done', 20, 700, T['on-primary'])
    text(card, 'Hint', 'Two left for today', 13, 400, '#DCE3FF')
    track = frame(card, 'Track', 296, 8, 'horizontal', fill='#5F7BE6', radius=4, sw='fill')
    shape(track, 'rect', 'Progress', 178, 8, '#FFFFFF', radius=4)

    lst = frame(b, 'List', 360, 300, 'vertical', gap=8, pad=[8, 16, 8, 16], sw='fill', sh='fill')
    rpc('proto.set_scroll', {'id': lst, 'behavior': 'vertical'})
    tasks = [('Water the plants', 'Kitchen and balcony', '08:00', True), ('Reply to the landlord', 'About the new contract', '09:30', True),
             ('Book the dentist', 'Any morning next week', '11:00', True), ('Buy a birthday card', 'For Saturday', '17:00', False),
             ('Take the bins out', 'Glass and paper', '20:00', False)]
    for title, sub, when, done in tasks:
        row = frame(lst, 'Task', 328, 60, 'horizontal', gap=12, pad=12, cross='center', fill=T['card'], radius=12, stroke=(T['outline'], 1),
                    sw='fill', sh='hug')
        if done:
            box = frame(row, 'Check', 22, 22, fill=T['success'], radius=6)
            v = rpc('node.create', {'kind': 'vector', 'parent': box, 'name': 'tick', 'd': 'M5 11 L9 15 L17 6'})['id']
            rpc('style.set_stroke', {'id': v, 'color': '#FFFFFF', 'weight': 2, 'align': 'center', 'cap': 'round', 'join': 'round'})
        else:
            frame(row, 'Check', 22, 22, radius=6, stroke=(T['outline'], 2))
        col = frame(row, 'Texts', 100, 40, 'vertical', gap=2, sw='fill', sh='hug')
        text(col, 'Title', title, 15, 500, T['muted'] if done else T['text'], decor='strikethrough' if done else 'none')
        text(col, 'Detail', sub, 12, 400, T['muted'])
        text(row, 'Time', when, 12, 500, T['muted'])

    act = frame(b, 'Actions', 360, 70, 'vertical', pad=[8, 16, 12, 16], sw='fill', sh='hug')
    btn = frame(act, 'Add button', 328, 48, 'horizontal', gap=8, main='center', cross='center', fill=T['primary'], radius=24, sw='fill')
    rpc('style.add_effect', {'id': btn, 'kind': 'drop_shadow', 'x': 0, 'y': 4, 'radius': 12, 'color': '#3457D559'})
    icon(btn, 'Plus', PLUS, color=T['on-primary'])
    text(btn, 'Label', 'Add task', 15, 600, T['on-primary'])

    shape(b, 'rect', 'Divider', 360, 1, T['outline'], sw='fill')
    nav = frame(b, 'Bottom nav', 360, 64, 'horizontal', main='space-around', cross='center', fill=T['card'], sw='fill')
    for name, ic, on in (('Home', HOME, True), ('Lists', LIST, False), ('Me', USER, False)):
        item = frame(nav, 'Nav item', 64, 48, 'vertical', gap=4, cross='center', sw='hug', sh='hug')
        icon(item, name, ic, color=T['primary'] if on else T['muted'])
        text(item, 'Label', name, 11, 600 if on else 500, T['primary'] if on else T['muted'])
    return b


# ---- 2. Layout: rows, columns, sizing -----------------------------------------------------------------

def layout(page, x):
    b = board(page, 'Layout', x, 360, 780, mode='vertical', gap=10, pad=16, fill=T['card'])
    for name, main in (('Row, start', 'start'), ('Row, center', 'center'), ('Row, end', 'end'), ('Row, space between', 'space-between')):
        label(b, name)
        r = demo(b, name, main=main)
        for i in range(3): tile(r, 'Tile')
    label(b, 'Fill shares what is left')
    r = demo(b, 'Row, fill')
    tile(r, 'Fixed', 56, 40, T['accent'])
    tile(r, 'Fill', 40, 40, sw='fill')
    tile(r, 'Fill', 40, 40, sw='fill')
    label(b, 'Column, centered')
    c = demo(b, 'Column, center', 'vertical', gap=6, cross='center')
    for w in (160, 100, 48): tile(c, 'Bar', w, 14)
    label(b, 'Wrap')
    wr = demo(b, 'Wrap', 'wrap', cross_gap=8)
    for word in ('One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'):
        chip = frame(wr, 'Chip', 60, 28, 'horizontal', pad=[6, 12, 6, 12], cross='center', fill=T['card'], radius=14, stroke=(T['outline'], 1),
                     sw='hug', sh='hug')
        text(chip, 'Label', word, 12, 500)
    label(b, 'A divider as tall as its row')
    h = frame(b, 'Hug row', 200, 60, 'horizontal', gap=12, pad=12, cross='center', radius=12, stroke=(T['outline'], 1), sw='hug', sh='hug')
    col = frame(h, 'Two lines', 80, 40, 'vertical', gap=2, sw='hug', sh='hug')
    text(col, 'Top', 'Distance', 12, 400, T['muted'])
    text(col, 'Bottom', '12.4 km', 16, 700)
    shape(h, 'rect', 'Divider', 1, 20, T['outline'], sh='fill')
    col = frame(h, 'Two lines', 80, 40, 'vertical', gap=2, sw='hug', sh='hug')
    text(col, 'Top', 'Time', 12, 400, T['muted'])
    text(col, 'Bottom', '1 h 05', 16, 700)
    label(b, 'Hug, with a minimum width')
    m = frame(b, 'Minimum', 160, 40, 'horizontal', pad=[10, 16, 10, 16], main='center', cross='center', fill=T['primary'], radius=20,
              sw='hug', sh='hug', min_w=200)
    text(m, 'Label', 'OK', 14, 600, T['on-primary'])
    return b


# ---- 3. Paint: fills, corners, strokes, effects ---------------------------------------------------------

def paint(page, x):
    b = board(page, 'Paint', x, 360, 520, mode='vertical', gap=10, pad=[16, 16, 28, 16], fill=T['card'])

    def row(name):
        label(b, name)
        return frame(b, name, 328, 64, 'horizontal', gap=12, sw='fill', sh='hug', clip=False)

    grad = lambda **kw: dict({'stops': [{'pos': 0, 'color': '#3457D5'}, {'pos': 1, 'color': '#F2994A'}]}, **kw)
    r = row('Fills')
    shape(r, 'rect', 'Solid', 56, 56, T['primary'])
    shape(r, 'rect', 'Top to bottom', 56, 56, grad(kind='linear', angle_deg=180))
    shape(r, 'rect', 'Left to right', 56, 56, grad(kind='linear', angle_deg=90))
    shape(r, 'rect', 'Corner to corner', 56, 56, grad(kind='linear', p0=[0, 0], p1=[1, 1]))
    shape(r, 'rect', 'Three stops', 56, 56, {'kind': 'linear', 'angle_deg': 90, 'stops': [
        {'pos': 0, 'color': '#3457D5'}, {'pos': 0.5, 'color': '#FFFFFF'}, {'pos': 1, 'color': '#2E9E6B'}]})
    r = row('Corners')
    shape(r, 'rect', 'Square', 56, 56, T['primary'])
    shape(r, 'rect', 'Round', 56, 56, T['primary'], radius=14)
    shape(r, 'rect', 'Each corner', 56, 56, T['primary'], radius=(28, 4, 28, 4))
    shape(r, 'ellipse', 'Circle', 56, 56, T['primary'])
    shape(r, 'ellipse', 'Oval', 56, 36, T['primary'])
    r = row('Strokes')
    outline(shape(r, 'rect', 'Thin', 56, 56, T['card']), T['text'], 1)
    outline(shape(r, 'rect', 'Thick, round', 56, 56, T['card'], radius=14), T['primary'], 4)
    outline(shape(r, 'ellipse', 'Ring', 56, 56, T['card']), T['accent'], 3)
    outline(shape(r, 'rect', 'On a tint', 56, 56, T['tile'], radius=8), T['success'], 2)
    r = row('Effects')
    s = shape(r, 'rect', 'Shadow', 56, 56, T['card'], radius=12)
    rpc('style.add_effect', {'id': s, 'kind': 'drop_shadow', 'x': 0, 'y': 4, 'radius': 12, 'color': '#1B1F2A40'})
    rpc('node.update', {'id': shape(r, 'rect', 'Half opacity', 56, 56, T['primary'], radius=12), 'opacity': 0.5})
    rpc('node.update', {'id': shape(r, 'rect', 'Faint', 56, 56, T['primary'], radius=12), 'opacity': 0.15})
    return b


# ---- 4. Type ----------------------------------------------------------------------------------------------

def type_(page, x):
    b = board(page, 'Type', x, 360, 640, mode='vertical', gap=10, pad=16, fill=T['card'])
    text(b, 'Display', 'Display 32', 32, 700, line_height=40)
    text(b, 'Title', 'Title 22, semibold', 22, 600, line_height=28)
    text(b, 'Body', 'Body text wraps inside the width it is given and keeps a line height of its own, so a paragraph takes '
                    'the same room in the design and on the phone.', 15, 400, sw='fill', line_height=22)
    text(b, 'Caption', 'Caption 12, tracked out', 12, 400, T['muted'], letter_spacing=0.6)
    r = frame(b, 'Weights', 328, 24, 'horizontal', gap=14, cross='center', sw='fill', sh='hug')
    for wgt, name in ((300, 'Light'), (400, 'Regular'), (500, 'Medium'), (700, 'Bold'), (900, 'Black')):
        text(r, name, name, 15, wgt)
    r = frame(b, 'Styles', 328, 24, 'horizontal', gap=14, cross='center', sw='fill', sh='hug')
    text(r, 'Italic', 'Italic', 15, 400, italic=True)
    text(r, 'Underline', 'Underline', 15, 400, decor='underline')
    text(r, 'Strike', 'Strikethrough', 15, 400, decor='strikethrough')
    text(r, 'Caps', 'Caps', 13, 700, T['primary'], text_case='upper', letter_spacing=1)
    text(b, 'Centered', 'Centered in the width', 15, 400, sw='fill', align_h='center')
    text(b, 'Right', 'Against the right edge', 15, 400, sw='fill', align_h='right')
    text(b, 'One line', 'One line only: the rest of this sentence is cut with an ellipsis at the edge of its box', 15, 400, w=328, h=20,
         auto_resize='truncate', max_lines=1)
    text(b, 'Two lines', 'Two lines at most. This paragraph needs three or four lines at this width, but the design stops it '
                         'after the second one and ends it with an ellipsis.', 15, 400, sw='fill', max_lines=2,
         line_height=22)
    box = frame(b, 'Label box', 328, 56, fill=T['tile'], radius=12, sw='fill')
    text(box, 'Centered both ways', 'Centered both ways', 15, 600, w=328, h=56, x=0, y=0, auto_resize='fixed', align_h='center',
         align_v='middle')
    text(b, 'Colored', 'Color from a token', 15, 600, T['success'])
    text(b, 'Natural', 'No line height set: these lines keep the distance the font itself asks for, here and on the phone.', 13, 400,
         T['muted'], sw='fill', line_height='auto')
    return b


# ---- 5. Vectors --------------------------------------------------------------------------------------------

def vectors(page, x):
    b = board(page, 'Vectors', x, 360, 220, mode='vertical', gap=10, pad=16, fill=T['card'])
    label(b, 'Filled paths')
    r = frame(b, 'Filled', 328, 24, 'horizontal', gap=16, cross='center', sw='fill', sh='hug')
    for name, ic in (('Home', HOME), ('List', LIST), ('User', USER), ('Plus', PLUS)):
        icon(r, name, ic)
    icon(r, 'Ring, even-odd', RING, color=T['primary'], fill_rule='evenodd')
    label(b, 'Stroked paths')
    r = frame(b, 'Stroked', 328, 24, 'horizontal', gap=16, cross='center', sw='fill', sh='hug')
    icon(r, 'Check', CHECK, color=T['success'], stroke=2.5)
    icon(r, 'Wave', WAVE, color=T['primary'], stroke=2)
    label(b, 'Shapes')
    r = frame(b, 'Shapes', 328, 40, 'horizontal', gap=16, cross='center', sw='fill', sh='hug')
    shape(r, 'polygon', 'Polygon', 40, 40, T['accent'])
    shape(r, 'star', 'Star', 40, 40, T['primary'])
    shape(r, 'ellipse', 'Half disc', 40, 40, T['success'], arc_start=0, arc_sweep=180)
    return b


# ---- 6. Free: children placed by x and y ---------------------------------------------------------------------

def free(page, x):
    b = board(page, 'Free', x, 360, 260, fill=T['surface'])
    shape(b, 'ellipse', 'Back', 120, 120, T['primary'], x=24, y=24)
    shape(b, 'ellipse', 'Middle', 120, 120, T['accent'], x=84, y=54)
    rpc('node.update', {'id': shape(b, 'ellipse', 'Front', 120, 120, T['success'], x=144, y=24), 'opacity': 0.8})
    card = frame(b, 'Card', 150, 70, 'vertical', gap=4, pad=12, fill=T['card'], radius=12, stroke=(T['outline'], 1), x=186, y=168)
    text(card, 'Title', 'Placed by x and y', 13, 700)
    text(card, 'Detail', 'x 186, y 168', 12, 400, T['muted'])
    text(b, 'Note', 'Layers overlap in their order', 12, 500, T['muted'], x=24, y=200)
    shape(b, 'rect', 'Past the edge', 80, 40, T['text'], x=320, y=12, radius=8)
    return b


def measure(page):
    """`exec` lays text out with estimated widths. A stdio session on the browser renderer measures with
    the real font when it renders, and saves the file."""
    p = subprocess.Popen([BLEED, '--file', OUT, 'mcp', '--renderer', 'browser'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)

    def call(i, method, params=None):
        p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': method, 'params': params or {}}) + '\n'); p.stdin.flush()
        t = time.time()
        while time.time() - t < 120:
            if select.select([p.stdout], [], [], 1)[0]:
                line = p.stdout.readline()
                if not line: break
                try: m = json.loads(line)
                except ValueError: continue
                if m.get('id') == i: return m
        sys.exit('bleed mcp: no answer to ' + method)
    try:
        call(1, 'initialize', {'protocolVersion': '2024-11-05', 'capabilities': {}, 'clientInfo': {'name': 'sample', 'version': '0'}})
        p.stdin.write(json.dumps({'jsonrpc': '2.0', 'method': 'notifications/initialized'}) + '\n'); p.stdin.flush()
        r = call(2, 'tools/call', {'name': 'render_png', 'arguments': {'page_id': page, 'scale': 0.1}})
        if 'error' in r or r.get('result', {}).get('isError'): sys.exit('bleed mcp render: %s' % str(r)[:300])
    finally:
        p.stdin.close()
        try: p.wait(30)
        except subprocess.TimeoutExpired: p.kill()


def estimated(root):
    n = [0, 0]

    def walk(t):
        if t.get('kind') == 'text':
            n[0] += 1; n[1] += 1 if t.get('metrics_estimated') else 0
        for c in t.get('children', []): walk(c)
    walk(rpc('tree.get', {'id': root, 'depth': 40}))
    return n[1], n[0]


def main():
    if not os.environ.get('BLEED_CHROME'): sys.exit('set BLEED_CHROME to a Chromium binary: text is measured with the real font')
    if os.path.exists(OUT): os.remove(OUT)
    subprocess.run([BLEED, 'new', OUT, '--sample', 'empty'], check=True, capture_output=True)
    page = rpc('page.list')['pages'][0]['id']
    rpc('page.rename', {'id': page, 'name': 'Compose sample', 'bg': '#D8DCE6'})
    rpc('token.create_collection', {'name': 'theme', 'modes': ['light']})
    for name, value in TOKENS.items():
        rpc('token.set', {'name': name, 'collection': 'theme', 'kind': 'color', 'values': {'light': value}})
    x = 0
    for make in (screen, layout, paint, type_, vectors, free):
        make(page, x); x += 400
    measure(page)
    left, total = estimated(page)
    stats = rpc('doc.stats')
    print('%s: 6 boards, %s layers, %d texts (%d still with estimated metrics)' % (os.path.relpath(OUT), stats['live_nodes'], total, left))


if __name__ == '__main__':
    main()
