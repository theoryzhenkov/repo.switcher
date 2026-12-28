#!/usr/bin/env python3
"""Drives the built switcher in a hidden terminal, with stand-ins for AeroSpace, Zellij,
Ghostty and `open`. Nothing on the real desktop is touched.

    tests/e2e.py path/to/switcher
"""

import fcntl, json, os, pty, shutil, socket, statistics, struct, subprocess, sys, tempfile, termios, threading, time

ESC, ENTER, UP, DOWN = b"\x1b", b"\r", b"\x1b[A", b"\x1b[B"
FOCUS_IN, FOCUS_OUT = b"\x1b[I", b"\x1b[O"
CTRL = {c: bytes([ord(c) - 96]) for c in "cnoxu"}
WINDOWS = "11\tcom.mitchellh.ghostty\tGhostty\tE\tdx | pi\n22\tcom.tidal.desktop\tTIDAL\tS\tSong\n44\tcom.mitchellh.ghostty\tGhostty\tE\tside notes | vim"

work = tempfile.mkdtemp(prefix="switcher-e2e-")
log, lock = [], threading.Lock()
held = []
state = {"windows": WINDOWS, "fail": False, "broken": False}


def note(entry):
    with lock:
        log.append((time.monotonic(), entry))


def answer(args):
    line = " ".join(args)
    if not line.startswith("list-windows --all") and line != "list-workspaces --all":
        note("aerospace " + line)
    if line.startswith("list-windows --all"):
        return 0, state["windows"], ""
    if line.startswith("list-windows --focused"):
        return 0, "11", ""
    if line.startswith("list-workspaces"):
        return 0, "E\nW" if line.endswith("--all") else "E", ""
    return (1, "", "Invalid window") if state["fail"] else (0, "", "")


def serve(listener):
    while True:
        conn, _ = listener.accept()
        with conn.makefile("rb") as reader:
            head = reader.read(8)
            if len(head) < 8:
                continue
            version, length = struct.unpack("<II", head)
            request = json.loads(reader.read(length))
        if state["broken"] or version != 1:
            # AeroSpace before 0.21 answers without a head, and may not hang up.
            conn.sendall(b'{"exitCode":1}')
            held.append(conn)
            continue
        code, out, err = answer(request["args"])
        reply = json.dumps({"exitCode": code, "stdout": out, "stderr": err, "serverVersionAndHash": "x"}).encode()
        reply = struct.pack("<II", 1, len(reply)) + reply
        # In two pieces, as a socket may.
        conn.sendall(reply[:9])
        time.sleep(0.001)
        conn.sendall(reply[9:])
        conn.close()


def stub(name, body):
    path = f"{work}/bin/{name}"
    with open(path, "w") as f:
        f.write("#!/bin/bash\n" + body)
    os.chmod(path, 0o755)


os.makedirs(f"{work}/bin")
os.makedirs(f"{work}/home/local/infra/prj.atlas")
os.makedirs(f"{work}/home/code/.hidden")
os.makedirs(f"{work}/home/code/web")
open(f"{work}/home/code/notes.txt", "w").close()
os.makedirs(f"{work}/home/.config/ghostty")
with open(f"{work}/home/.config/ghostty/switcher-favorites", "w") as f:
    f.write("* TIDAL = music\nCalculator = sums\n")
os.mkfifo(f"{work}/calls")
stub("zellij", "echo 'dx [Created 1h ago] '; echo 'away [Created 1h ago] '; echo 'a + b [Created 1h ago] (EXITED - x)'\n")
stub("open", f'echo "open $*" > {work}/calls\n')
stub("aerospace", f'[ -e {work}/down ] && {{ echo "versions are incompatible" >&2; exit 1; }}; echo "cli $*" > {work}/calls; [ "$2" = --focused ] && echo 11; exit 0\n')
stub("osascript", f"""if [ "$1" = -l ]; then [ "$3" = -e ] && [ $# -gt 4 ] && {{ echo "control $5 $6 $7" > {work}/calls; exit; }}; while IFS= read -r line; do echo "${{line:+SHOW }}${{line:-HIDE}}" > {work}/calls; done
else shift 2; printf 'new'>{work}/m.$$; for a in "$@"; do printf ' [%s]' "$a">>{work}/m.$$; done; echo >>{work}/m.$$; cat {work}/m.$$ > {work}/calls; fi
""")


def calls():
    fd = os.open(f"{work}/calls", os.O_RDWR)
    pending = b""
    while True:
        pending += os.read(fd, 65536)
        *lines, pending = pending.split(b"\n")
        for line in lines:
            note(line.decode())


sock = f"{work}/s"
listener = socket.socket(socket.AF_UNIX)
listener.bind(sock)
listener.listen(8)
threading.Thread(target=serve, args=(listener,), daemon=True).start()
threading.Thread(target=calls, daemon=True).start()

pid, tty = pty.fork()
if pid == 0:
    os.environ.update(PATH=f"{work}/bin:/usr/bin:/bin", HOME=f"{work}/home", TERM="xterm-ghostty", SWITCHER_AEROSPACE_SOCKET=sock, SWITCHER_PROJECTS=f"{work}/none/*:~/local/*/prj.*:~/code/*", SWITCHER_DIR="~/local")
    os.execv(sys.argv[1], [sys.argv[1]])
fcntl.ioctl(tty, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
output = []


def pump():
    while True:
        try:
            data = os.read(tty, 65536)
        except OSError:
            return
        if not data:
            return
        output.append((time.monotonic(), data))


threading.Thread(target=pump, daemon=True).start()


def reset():
    with lock:
        log.clear()


def press(keys, settle=0.25):
    os.write(tty, keys)
    time.sleep(settle)


failures = 0


def expect(name, got, want):
    global failures
    ok = got == want
    failures += not ok
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n      got  {got}\n      want {want}"))


def step(name, query, key, want):
    press(FOCUS_IN, 0.3)
    if query:
        press(query.encode())
    reset()
    press(key, 0.5)
    with lock:
        got = [e for _, e in log]
    expect(name, got, want)
    press(FOCUS_OUT)


def screen_after(keys, settle=0.3):
    output.clear()
    press(keys, settle)
    return b"".join(d for _, d in output)


time.sleep(1)
first = b"".join(d for _, d in output)
expect("names its window and lists", [t in first for t in (b"ghostty-switcher", b"away", b"TIDAL", b"atlas")], [True] * 4)
FOCUSED = "aerospace list-windows --focused --format %{window-id}"
home = f"{work}/home"
step("esc hides", "", ESC, ["HIDE"])
step("the window underneath hides", "sess dx", ENTER, [FOCUSED, "HIDE"])
step("another window takes focus", "tidal", ENTER, [FOCUSED, "aerospace focus --window-id 22"])
step("another Ghostty window gets the keyboard, so the picker hides", "win ghostty", ENTER, [FOCUSED, "aerospace focus --window-id 44", "SHOW side notes"])
step("an alias finds its window", "music", ENTER, [FOCUSED, "aerospace focus --window-id 22"])
step("a favourite is first", "", ENTER, [FOCUSED, "aerospace focus --window-id 22"])
step("option and a number", "", b"\x1b1", [FOCUSED, "aerospace focus --window-id 22"])
step("an alias without a star", "sums", ENTER, ["open /System/Applications/Calculator.app"])
step("a detached session opens", "sess away", ENTER, [f"new [away] [{home}/local]"])
step("a stopped session with spaces opens", "sess a+b", ENTER, [f"new [a + b] [{home}/local]"])
step("a project opens", "proj atlas", ENTER, [f"new [atlas] [{home}/local/infra/prj.atlas]"])
step("a folder matched by a star alone opens", "proj web", ENTER, [f"new [web] [{home}/code/web]"])
step("files and hidden folders are not projects", "proj !atlas !web", ENTER, [])
step("an app launches", "app calculator", ENTER, ["open /System/Applications/Calculator.app"])
step("^n takes any name", 'zz "q" $x', CTRL["n"], [f'new [zz "q" $x] [{home}/local]'])
step("^n refuses a dash", "-x", CTRL["n"], [])
step("^o brings the window", "tidal", CTRL["o"], ["aerospace list-workspaces --focused", "aerospace move-node-to-workspace --window-id 22 E", FOCUSED, "aerospace focus --window-id 22"])
step("^x closes the window", "tidal", CTRL["x"], ["aerospace close --window-id 22"])
step("^x leaves apps alone", "app calculator", CTRL["x"], [])
step("tab: move to a workspace", "tidal", b"\tmw", ["aerospace move-node-to-workspace --window-id 22 W"])
step("tab: fullscreen", "tidal", b"\tf", ["aerospace fullscreen --window-id 22", FOCUSED, "aerospace focus --window-id 22"])
step("tab: float", "tidal", b"\tt", ["aerospace layout --window-id 22 floating tiling"])
step("tab: quit a window's app", "win tidal", b"\tq", ["control quit com.tidal.desktop TIDAL"])
step("tab: restart an app", "app calculator", b"\tr", ["control restart /System/Applications/Calculator.app Calculator"])
step("tab: arrows and enter", "app calculator", b"\t" + DOWN + DOWN + ENTER, ["control kill /System/Applications/Calculator.app Calculator"])
step("tab: show a project in Finder", "proj web", b"\ts", [f"open -R {home}/code/web"])
step("tab: escape does nothing", "tidal", b"\t" + ESC, [])
step("nothing matches", "qqqqqq", ENTER, [])
step("arrows select", "", DOWN + DOWN + DOWN + DOWN + UP + ENTER, [f"new [a + b] [{home}/local]"])

state["fail"] = True
press(FOCUS_IN + b"tidal")
expect("a failure is shown", b"Invalid window" in screen_after(ENTER), True)
state["fail"] = False
press(FOCUS_OUT)

press(FOCUS_IN)
state["broken"] = True
press(b"tidal")
reset()
press(ENTER, 0.6)
with lock:
    got = [e for _, e in log]
expect("another protocol version falls back to the command", got, ["cli list-windows --focused --format %{window-id}", "cli focus --window-id 22", "cli list-windows --all --format %{window-id}%{tab}%{app-bundle-id}%{tab}%{app-name}%{tab}%{workspace}%{tab}%{window-title}"])
state["broken"] = False
press(FOCUS_OUT)

state["broken"] = True
open(f"{work}/down", "w").close()
expect("without AeroSpace it says so", b"incompatible" in screen_after(FOCUS_IN, 0.6), True)
reset()
press(b"sess dx" + ENTER, 0.5)
with lock:
    got = [e for _, e in log]
expect("and sessions still open", got, [f"new [dx] [{home}/local]"])
os.remove(f"{work}/down")
state["broken"] = False
press(FOCUS_OUT)

state["windows"] = WINDOWS + "\n33\tx.new\tNewcomer\tE\thello"
expect("appearing reads the list again", b"Newcomer" in screen_after(FOCUS_IN), True)
press(b"tidal")
expect("hiding clears the query", b"dx" in screen_after(FOCUS_OUT), True)


def latency(name, keys, seen, before=b"", rounds=15):
    took = []
    for _ in range(rounds):
        press(FOCUS_IN + before, 0.2)
        reset()
        output.clear()
        start = time.monotonic()
        os.write(tty, keys)
        while time.monotonic() - start < 2:
            at = seen()
            if at:
                took.append((at - start) * 1000)
                break
            time.sleep(0.0002)
        press(FOCUS_OUT, 0.1)
    took.sort()
    print(f"      {name}: {statistics.median(took):.1f} ms ({took[0]:.1f}-{took[-1]:.1f})")


def logged(text):
    def seen():
        with lock:
            return next((t for t, e in log if e.startswith(text)), None)
    return seen


print("times, our side only")
latency("key to redraw", b"t", lambda: next((t for t, _ in output), None))
latency("esc to hide", ESC, logged("HIDE"))
latency("enter to focus", ENTER, logged("aerospace focus"), b"tidal")

# Say that the terminal has the Kitty keyboard protocol, as Ghostty does: keys then arrive whole.
press(b"\x1b[?0u")
step("kitty: typing and enter", "\x1b[116;;116u\x1b[116;1:3u\x1b[105;;105u\x1b[100;;100u", b"\x1b[13u", [FOCUSED, "aerospace focus --window-id 22"])
step("kitty: option and a number", "", b"\x1b[49;3u", [FOCUSED, "aerospace focus --window-id 22"])
step("kitty: tab and a letter", "\x1b[116;;116u\x1b[105;;105u\x1b[100;;100u", b"\x1b[9u\x1b[120;;120u", ["aerospace close --window-id 22"])
step("kitty: ^n", "\x1b[122;;122u", b"\x1b[110;5u", [f"new [z] [{home}/local]"])
latency("kitty: esc to hide", b"\x1b[27u", logged("HIDE"))

press(FOCUS_IN + b"\x1b[99;5u", 0.8)
done, status = os.waitpid(pid, os.WNOHANG)
helpers = subprocess.run(["pgrep", "-f", f"{work}/bin/osascript"], capture_output=True, text=True).stdout
expect("^c ends it, and the helper", (done == pid, status, helpers), (True, 0, ""))
shutil.rmtree(work)
sys.exit(1 if failures else 0)
