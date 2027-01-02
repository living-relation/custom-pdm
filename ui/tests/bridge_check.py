#!/usr/bin/env python3
"""bridge_check: the simulator bridge (sim_bridge.py --slcan-tcp) must outlive a bad or slow PC tool.
A user saw "Adapter: Disconnected" a few minutes after the start. Each check has its own bridge.
usage: python3 ui/tests/bridge_check.py <sim out dir> [port]     (exit 1 on any FAIL)"""
import os, signal, socket, subprocess, sys, time
SO = sys.argv[1]; PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 3399; res = []
HERE = os.path.dirname(os.path.abspath(__file__))

def link():
    for _ in range(100):
        try: return socket.create_connection(('localhost', PORT), timeout=3)
        except OSError: time.sleep(.1)
    raise RuntimeError('the bridge does not answer')

def frames(c, seconds):
    """messages heard in this time, or -1 when the bridge hung up"""
    c.settimeout(.2); n = 0; end = time.monotonic() + seconds
    while time.monotonic() < end:
        try: d = c.recv(65536)
        except TimeoutError: continue
        except OSError: return -1
        if not d: return -1
        n += d.count(b't')
    return n

def case(name, act, most=99):
    p = subprocess.Popen([sys.executable, os.path.join(HERE, 'sim_bridge.py'), SO, '--slcan-tcp', str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        c = link(); c.sendall(b'C\rS8\rO\r'); before = frames(c, 2); act(c, p); after = frames(c, 3); alive = p.poll() is None
        ok = 0 < before and 0 < after < most * before and alive; res.append(ok)
        print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f' : heard {before}, then {after} (-1 = hung up), bridge {"runs" if alive else "ended"}'), flush=True); c.close()
    finally: p.kill(); p.wait()

def busy(c, p):                                                # the PC tool does not read for a while (a small buffer stands in for a long time)
    c.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048); time.sleep(25)
def sleep(c, p): p.send_signal(signal.SIGSTOP); time.sleep(20); p.send_signal(signal.SIGCONT)      # the PC slept
case('a garbled line does not end the bridge', lambda c, p: c.sendall(b'tXYZ8zz\rt1\rt1238\rt12381\r\xff\xfe\rt00\r'))
case('a PC tool that is busy for 25 s is not hung up on', busy)
case('the PC slept for 20 s: the bridge goes on from there, without playing it all back at once', sleep, 4)

def second(c, p):                                              # started twice, or a test run on the same folder
    q = subprocess.Popen([sys.executable, os.path.join(HERE, 'sim_bridge.py'), SO, '--slcan-tcp', str(PORT + 1)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2); q.kill(); q.wait()
case('a second bridge on the same folder does not end the first', second)

def log_case(name, sig, *words):                                # the log says why the bridge ended
    log = os.path.join(SO, f'bridge{PORT}.log')
    if os.path.exists(log): os.remove(log)
    p = subprocess.Popen([sys.executable, os.path.join(HERE, 'sim_bridge.py'), SO, '--slcan-tcp', str(PORT), '--log', log])
    try: link().close(); time.sleep(.5); p.send_signal(sig); p.wait(10)
    finally: p.kill(); p.wait()
    text = open(log).read(); os.remove(log); ok = all(w in text for w in ('bridge started', 'connected', *words)); res.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '\n' + text), flush=True)
log_case('log: closed by Windows or WSL', signal.SIGHUP, 'stopped by SIGHUP', 'bridge ended')
log_case('log: stopped while waiting for the app', signal.SIGTERM, 'stopped by SIGTERM', 'bridge ended')
log_case('log: a crash inside the simulated firmware', signal.SIGSEGV, 'Segmentation fault', 'sim_bridge.py')
print(f'{sum(res)} of {len(res)} PASS'); sys.exit(0 if all(res) else 1)
