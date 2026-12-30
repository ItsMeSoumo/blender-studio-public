
import os, sys, json, math, hashlib, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter
D = os.path.dirname(os.path.abspath(__file__)); O = D + '/tex/screen'; W, H = 720, 1280; os.makedirs(O, exist_ok=True)
_f = {}
def F(s): s = int(s); _f.setdefault(s, ImageFont.truetype(D + '/src/Montserrat-ExtraBold.ttf', s)); return _f[s]
WHITE, RED, GREEN, AMBER, GREY = (255, 255, 255), (255, 45, 40), (30, 215, 90), (255, 190, 25), (150, 165, 185)
def T(d, x, y, s, size, c=WHITE, a='mm', maxw=None):
    while maxw and d.textlength(s, font=F(size)) > maxw: size -= 2
    d.text((x, y), s, font=F(size), fill=c, anchor=a)
def grad(a, b, glow=None):
    im = Image.new('RGB', (1, H)); [im.putpixel((0, y), tuple(int(p + (q - p) * y / H) for p, q in zip(a, b))) for y in range(H)]; im = im.resize((W, H))
    if glow:
        x, y, r, c, k = glow; m = Image.new('L', (W // 8, H // 8)); ImageDraw.Draw(m).ellipse([(x - r) / 8, (y - r) / 8, (x + r) / 8, (y + r) / 8], fill=int(255 * k)); m = m.filter(ImageFilter.GaussianBlur(r / 22)).resize((W, H), Image.BICUBIC); im.paste(Image.new('RGB', (W, H), c), (0, 0), m)
    return im
def battery(d, x, y, h, on=True, c=RED):
    w = h * 1.9; l = max(3, int(h * .1)); d.rounded_rectangle([x, y - h / 2, x + w, y + h / 2], h * .24, outline=c if on else (90, 40, 45), width=l); d.rounded_rectangle([x + w + l * .7, y - h * .2, x + w + l * 2, y + h * .2], l * .6, fill=c if on else (90, 40, 45))
    if on: d.rounded_rectangle([x + l * 1.9, y - h / 2 + l * 1.9, x + l * 1.9 + h * .2, y + h / 2 - l * 1.9], l * .6, fill=c)
    return w + l * 2
def bars(d, x, y, h, n, k=1.0, off=(105, 118, 140), c=WHITE):
    w = h * .22
    for i in range(4):
        hh = h * (.34 + .22 * i); X = x + i * w * 1.42; d.rounded_rectangle([X, y - hh, X + w, y], w * .28, fill=off)
        if i < n: q = hh * (k if i == n - 1 else 1); d.rounded_rectangle([X, y - q, X + w, y], w * .28, fill=c)
def status(im, clock, sig=0, k=1.0, bat=True):
    d = ImageDraw.Draw(im); bars(d, 30, 78, 50, sig, k)
    if sig == 0: T(d, 112, 56, 'No Service', 40, WHITE, 'lm')
    else: T(d, 112, 56, clock, 44, WHITE, 'lm')
    d.rounded_rectangle([474, 14, 706, 98], 30, fill=(10, 10, 16)); T(d, 590, 55, '1%', 58, RED if bat else (90, 40, 45), 'rm'); battery(d, 604, 56, 44, bat)
def handset(im, x, y, r, up=True, turn=0):
    k = 4; R = int(r * k); b = Image.new('L', (2 * R, 2 * R)); d = ImageDraw.Draw(b); c = R; a = R * .52; w = int(R * .24)
    d.arc([c - a, c - a * .62, c + a, c + a * 1.38], 200, 340, fill=255, width=w)
    for s in (-1, 1): X = c + s * a * .86; d.rounded_rectangle([X - R * .17, c - R * .05, X + R * .17, c + R * .27], R * .08, fill=255)
    b = b.rotate((-135 if up else 0) + turn, center=(c, c + R * .06), resample=Image.BICUBIC).resize((2 * r, 2 * r), Image.LANCZOS); d = ImageDraw.Draw(im); col = GREEN if up else RED
    big = Image.new('L', (4 * r + 8, 4 * r + 8)); ImageDraw.Draw(big).ellipse([4, 4, 4 * r + 3, 4 * r + 3], fill=255); m = big.resize((2 * r + 4, 2 * r + 4), Image.LANCZOS)
    im.paste(Image.new('RGB', m.size, col), (int(x - r - 2), int(y - r - 2)), m); im.paste(Image.new('RGB', b.size, WHITE), (int(x - r), int(y - r)), b)
def tile(im, x, y, w, h, c): 
    m = Image.new('L', (W, H)); ImageDraw.Draw(m).rounded_rectangle([x, y, x + w, y + h], 54, fill=255); im.paste(Image.new('RGB', (W, H), c), (0, 0), m)
HOME = None
def home(clock='14:07', sig=0, k=1.0, bat=True, pop=0.0):
    global HOME
    if HOME is None:
        HOME = grad((14, 32, 74), (196, 88, 96), (520, 640, 210, (255, 190, 120), .75)); d = ImageDraw.Draw(HOME)
        for j, (y0, c) in enumerate([(820, (92, 56, 98)), (930, (56, 40, 82)), (1050, (26, 24, 56))]): d.polygon([(0, H)] + [(x, y0 + 46 * math.sin(x / (150 - 25 * j) + j * 2) + 24 * math.sin(x / 61 + j)) for x in range(0, W + 8, 8)] + [(W, H)], fill=c)
    im = HOME.copy(); status(im, clock, sig, k, bat); d = ImageDraw.Draw(im); T(d, W / 2, 330, clock, 262, maxw=670)
    tile(im, 36, 620, 312, 420, (18, 24, 44)); tile(im, 372, 620, 312, 420, (18, 24, 44) if bat else (12, 14, 26)); d = ImageDraw.Draw(im)
    if sig == 0:
        bars(d, 92, 850, 170, 0, off=(120, 132, 155)); [d.line([192 - 78, 762 - 78 * s, 192 + 78, 762 + 78 * s], fill=RED, width=26) for s in (1, -1)]; T(d, 192, 945, 'No signal', 50, WHITE, maxw=270)
    else:
        g = 1 + .16 * pop; bars(d, 192 - 100 * g, 850, 170 * g, sig, k, c=GREEN); T(d, 192, 945, '1 bar', 74, GREEN)
    T(d, 528, 770, '1%', 176, RED if bat else (70, 28, 34), maxw=280); battery(d, 448, 945, 82, bat); return im
def call(clock, title, tc=WHITE, bg=((22, 28, 48), (8, 10, 20)), glow=None, sig=1):
    im = grad(*bg, glow); status(im, clock, sig); return im
def s_home(t): return home()
def s_bars(t):
    if t < .3: return home()
    u = (t - .3) * 1.0; k = 1 - math.exp(-7 * u) * math.cos(17 * u) if u < .9 else 1; return home(sig=1, k=max(.02, k), pop=max(0, math.exp(-4 * u) * math.cos(9 * u)) if u < .9 else 0)
def s_dial(t, clock='14:07'):
    im = call(clock, ''); d = ImageDraw.Draw(im); T(d, W / 2, 262, '911', 290, maxw=640)
    for i, c in enumerate('123456789*0#'): x, y = 130 + 230 * (i % 3), 490 + 128 * (i // 3); d.rounded_rectangle([x - 100, y - 54, x + 100, y + 54], 40, fill=(44, 52, 76)); T(d, x, y + (12 if c == '*' else 0), c, 74)
    handset(im, 360, 1112, 132); return im
def s_dialb(t): return s_dial(t, '14:08')
def scam(im, y=560, s=196): d = ImageDraw.Draw(im); T(d, W / 2, y, 'SCAM', s, WHITE, maxw=640); T(d, W / 2, y + 180, 'LIKELY', s, WHITE, maxw=640)
def s_incoming(t):
    p = t % 1.0; a = max(0, math.sin(p * math.pi)) ; im = call('14:07', '', bg=((int(120 + 90 * a), 14, 22), (40, 6, 14))); d = ImageDraw.Draw(im); T(d, W / 2, 180, 'Incoming call', 72, (255, 214, 205), maxw=620)
    d.polygon([(360, 250), (455, 415), (265, 415)], fill=AMBER); d.rounded_rectangle([349, 300, 371, 366], 9, fill=(60, 10, 10)); d.ellipse([348, 378, 372, 402], fill=(60, 10, 10)); scam(im)
    for i in range(2): q = ((p + i * .5) % 1); r = 122 + 62 * q; c = tuple(int(30 + (g - 30) * (1 - q)) for g in GREEN); d.ellipse([535 - r, 1010 - r, 535 + r, 1010 + r], outline=c, width=max(2, int(12 * (1 - q))))
    handset(im, 185, 1010, 118, False); handset(im, 535, 1010, 118, True, 13 * math.sin(p * 25) if p < .6 else 0); return im
def s_robot(t):
    im = call('14:07', '', bg=((58, 16, 28), (14, 8, 16))); d = ImageDraw.Draw(im); scam(im, 250, 190); T(d, W / 2, 600, '00:%02d' % (1 + int(t)), 128, WHITE)
    for i in range(13): h = 16 + 92 * abs(math.sin(t * 9 + i * 1.7) * math.sin(t * 5.3 + i * .6)) * math.sin((i + .5) / 13 * math.pi); d.rounded_rectangle([114 + i * 40, 790 - h, 114 + i * 40 + 20, 790 + h], 10, fill=AMBER)
    handset(im, 360, 1064, 142, False); return im
def s_ended(t): return home('14:08', 1, 1.0, not (.45 <= t < .75))
def s_calling(t):
    im = call('14:08', '', bg=((16, 58, 52), (6, 14, 22))); d = ImageDraw.Draw(im); T(d, W / 2, 330, '911', 330, maxw=660); T(d, W / 2 - 30, 610, 'Calling', 124, (150, 255, 190), maxw=520); n = int(t * 3) % 4
    for i in range(3): x = 285 + i * 75; d.ellipse([x - 20, 745 - 20, x + 20, 745 + 20], fill=GREEN if i < n else (40, 74, 70))
    handset(im, 360, 1064, 142, False); return im
JUMP, ROLL = 1.0, 1.2
def hold_time(t):
    if t < JUMP: return int(t)
    if t < JUMP + ROLL: u = (t - JUMP) / ROLL; return int(1 + 15856 * u * u * (3 - 2 * u))
    return 15857 + int(t - JUMP - ROLL)
def s_hold(t):
    m = 14 * 60 + 8 + hold_time(t) // 60; im = call('%02d:%02d' % (m // 60, m % 60), '', bg=((70, 44, 6), (16, 11, 8))); d = ImageDraw.Draw(im); T(d, W / 2, 210, '911', 170, WHITE); T(d, W / 2, 420, 'ON', 270, AMBER); T(d, W / 2, 650, 'HOLD', 270, AMBER, maxw=680)
    s = hold_time(t); T(d, W / 2, 880, '%02d:%02d' % (s // 60, s % 60) if s < 60 else '%02d:%02d:%02d' % (s // 3600, s // 60 % 60, s % 60), 138, WHITE, maxw=660)
    for i in range(3): x, y = 270 + i * 90, 1020 - 24 * max(0, math.sin(t * 5 - i * .9)); d.ellipse([x - 21, y - 21, x + 21, y + 21], fill=AMBER)
    handset(im, 360, 1170, 88, False); return im
def s_connected(t):
    im = call('18:33', '', bg=((14, 150, 70), (4, 50, 34))); d = ImageDraw.Draw(im); T(d, W / 2, 330, '911', 330, maxw=660); T(d, W / 2, 600, 'Connected', 130, WHITE, maxw=650); T(d, W / 2, 790, '00:%02d' % int(t), 150, WHITE); handset(im, 360, 1064, 142, False); return im
def s_dead(t):
    im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    if t < .25: battery(d, 250, 640, 104, True, (255, 60, 50))
    return im
STATES = dict(home_nosignal=(s_home, .1), bars=(s_bars, 1.4), dial911=(s_dial, .1), dial911b=(s_dialb, .1), incoming=(s_incoming, 1.0), robot=(s_robot, 4.0), ended=(s_ended, 1.0), calling=(s_calling, 1.34), hold=(s_hold, 8.0), connected=(s_connected, 3.0), dead=(s_dead, .4))
if __name__ == '__main__':
    want = sys.argv[1:] or list(STATES); p = O + '/index.json'; idx = json.load(open(p)) if os.path.exists(p) and sys.argv[1:] else {}
    for s in want:
        fn, dur = STATES[s]; [os.remove(f) for f in glob.glob(O + '/%s_*' % s)]; L, last = [], None
        for i in range(max(1, round(dur * 30))):
            if s in ('robot', 'hold') and i % 3: continue
            im = fn(i / 30); h = hashlib.md5(im.tobytes()).hexdigest()
            if h != last: n = '%s_%03d.jpg' % (s, i); im.save(O + '/' + n, quality=84); L.append([round(i / 30, 4), n]); last = h
        idx[s] = L; print(s, len(L))
    json.dump(idx, open(p, 'w')); print(sum(os.path.getsize(f) for f in glob.glob(O + '/*')) / 1e6, 'MB')
    pick = [('home_nosignal', 0), ('bars', .42), ('bars', 1.3), ('dial911', 0), ('incoming', .4), ('robot', 1.2), ('ended', .5), ('calling', .8), ('hold', .3), ('hold', 1.6), ('hold', 3), ('connected', 1.1), ('dead', .1)]
    sh = Image.new('RGB', (7 * 250, 2 * 440), (60, 60, 60)); [sh.paste(STATES[s][0](t).resize((240, 427), Image.LANCZOS), (i % 7 * 250 + 5, i // 7 * 440 + 5)) for i, (s, t) in enumerate(pick)]; sh.save(D + '/test/screens.png')
