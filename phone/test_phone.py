"""Test of the phone sticks: real page in WebKit (Safari's engine) at iPhone size -> server.mjs -> Unreal -> back.

Needs: pip install playwright, playwright install webkit. Run: python -X utf8 phone/test_phone.py [picture folder]
The fingers are simulated events. Real touch and iPhone gestures need a test on the iPhone.
Starts its own server and its own game (no window, no graphics card), and stops only those two.
"""
import os, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
EDITOR = Path.home() / 'Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
failed = 0

def check(name, value, low, high):
    global failed
    good = low <= value <= high
    failed += not good
    print(f"  {'ok  ' if good else 'FAIL'} {name:58} {value:9.3f}   want {low} to {high}")

def start_game():
    return subprocess.Popen([EDITOR, ROOT / 'unreal/SiskinSim/SiskinSim.uproject', '/Game/Field', '-game', '-nullrhi', '-unattended', '-nosound',
                             '-ExecCmds=t.MaxFPS 60'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

server = subprocess.Popen(['node', ROOT / 'phone/server.mjs'], stdout=subprocess.DEVNULL)
game = None
try:
    with sync_playwright() as p:
        browser = p.webkit.launch()
        page = browser.new_context(viewport={'width': 874, 'height': 402}, device_scale_factor=3, is_mobile=True, has_touch=True).new_page()
        page.on('pageerror', lambda e: check(f'page error: {e}', 1, 0, 0))
        for _ in range(20):
            try: page.goto('http://localhost:8123/'); break
            except Exception: time.sleep(0.25)
        page.evaluate("""() => { window.last = null; const old = socket.onmessage;
            window.hook = () => { const f = socket.onmessage; socket.onmessage = e => { last = e.data.split(' ').map(Number); f(e); }; }; hook(); }""")
        page.wait_for_timeout(600)
        print('page without the game:', page.inner_text('#link'))
        check('says that the game is not running', page.inner_text('#link').startswith('Start the game'), 1, 1)

        game = start_game()
        page.wait_for_function('last !== null', timeout=120000)
        page.wait_for_timeout(1500)
        state = lambda: dict(zip(('hold', 'mode', 'throttle', 'roll', 'pitch', 'yaw', 'height', 'stamp'), page.evaluate('last')))

        def finger(kind, pad, n, x=0.0, y=0.0):
            """A finger on a pad; x, y in stick units from the pad's center. Fingers 1 and 2 can be down together."""
            page.evaluate("""([kind, pad, n, x, y]) => { const el = document.getElementById(pad), b = el.getBoundingClientRect(), r = el.clientWidth * 0.35;
                el.setPointerCapture = () => {};
                el.dispatchEvent(new PointerEvent(kind, {pointerId: n, pointerType: 'touch', bubbles: true,
                    clientX: b.left + b.width / 2 + x * r, clientY: b.top + b.height / 2 - y * r})); }""", [kind, pad, n, x, y])

        def tap(button):
            page.locator('#' + button).tap(); page.wait_for_timeout(300)

        s = state()
        check('start: on the pad (m)', s['height'], 0, 0.1)
        finger('pointerdown', 'left', 1); finger('pointermove', 'left', 1, 0, 1); page.wait_for_timeout(700)
        finger('pointerup', 'left', 1); page.wait_for_timeout(1500)
        s = state(); up = s['height']
        check('left stick up, then released: height (m)', up, 0.5, 6)
        track = [up]
        for _ in range(6): page.wait_for_timeout(1000); track.append(state()['height'])
        print('       height, one value per second:', ' '.join(f'{h:.3f}' for h in track))
        check('height hold: further climb after release (m)', track[-1] - track[0], -0.5, 0.5)
        check('height hold: change in the last second (m)', abs(track[-1] - track[-2]), 0, 0.02)

        finger('pointerdown', 'left', 1); finger('pointerdown', 'right', 2)
        finger('pointermove', 'left', 1, 0.5, 0); finger('pointermove', 'right', 2, 0.6, 0.3); page.wait_for_timeout(300)
        s = state()
        if SHOTS: page.screenshot(path=SHOTS / 'phone_landscape.png')
        check('two fingers: right stick right = roll right', s['roll'], 0.55, 0.6)
        check('two fingers: right stick up = lean forward', s['pitch'], 0.24, 0.3)
        check('two fingers: left stick right = turn right', s['yaw'], 0.45, 0.5)
        finger('pointerup', 'left', 1); finger('pointerup', 'right', 2); page.wait_for_timeout(1500)
        s = state()
        check('released: all three are zero', abs(s['roll']) + abs(s['pitch']) + abs(s['yaw']), 0, 0)

        tap('M'); check('Mode button: acro', state()['mode'], 1, 1)
        tap('M'); check('Mode button again: angle', state()['mode'], 0, 0)
        before = state()['throttle']
        tap('H'); s = state()
        check('Height hold button: off', s['hold'], 0, 0)
        check('height hold off: throttle change', abs(s['throttle'] - before), 0, 0.03)
        check('the stick shows the same throttle', page.evaluate('(left.y + 1) / 2') - s['throttle'], -0.01, 0.01)
        tap('R'); s = state()
        check('Restart button: height (m)', s['height'], 0, 0.1)
        check('Restart button: throttle', s['throttle'], 0, 0.01)
        tap('H'); check('Height hold button: on', state()['hold'], 1, 1)

        # Link loss in flight: climb, close the page's link for 1.5 s with the stick up, connect again.
        finger('pointerdown', 'left', 1); finger('pointermove', 'left', 1, 0, 1); page.wait_for_timeout(700)
        finger('pointerup', 'left', 1); tap('M'); high = state()['height']
        finger('pointerdown', 'right', 2); finger('pointermove', 'right', 2, 0, 0.3); page.wait_for_timeout(200)
        page.evaluate('() => { socket.onclose = null; socket.close(); last = null; }')
        finger('pointerup', 'right', 2)
        page.wait_for_timeout(1500); page.evaluate('() => { connect(); hook(); }'); page.wait_for_timeout(700)
        s = state()
        check('after a lost link in acro: back in angle mode', s['mode'], 0, 0)
        check('after a lost link: still in the air (m)', s['height'], high - 1.5, high + 1.5)

        page.wait_for_timeout(1500)
        check('control delay there and back, this computer only (ms)', page.evaluate('delay'), 0, 60)
        check('page says Connected', page.inner_text('#link').startswith('Connected'), 1, 1)
        if SHOTS:
            page.set_viewport_size({'width': 402, 'height': 874}); page.wait_for_timeout(200)
            page.screenshot(path=SHOTS / 'phone_portrait.png')
        browser.close()
finally:
    for process in (game, server):
        if process: process.kill(); process.wait()
print(f"{'PASS' if not failed else 'FAIL'}: {failed} failed")
sys.exit(bool(failed))
