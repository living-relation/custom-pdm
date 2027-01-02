#!/usr/bin/env python3
"""Worst-case stack use of every firmware thread and of nested interrupts, from the compiler's own call graph.
Nothing at run time checks a stack (CH_DBG_ENABLE_STACK_CHECK is off): a stack that is too small overwrites its
neighbour without a message. Builds each custom board with GCC's -fcallgraph-info=su (same -O0 as the real build, LTO
off so each function keeps its own frame record), then adds up frames along every call path.
Per thread the larger of: asleep = deepest path + the saved registers; preempted = deepest path outside a kernel lock
+ two exception frames + the preemption call + saved registers (ARMv7-M port, chcore.c / chcoreasm.S).
Interrupts: every priority level nested once, each caught at its deepest point outside a lock, the top one in full.
Calls through a pointer are added by hand below (CALLS); the run lists any it does not know.
Usage: python3 stack_check.py <ChibiOS clone> [board ...]     arm-none-eabi-* on PATH. About 1 min a board."""
import collections, glob, os, re, shutil, subprocess, sys, tempfile
FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CHIBI = os.path.abspath(sys.argv[1])
BOARDS = sys.argv[2:] or ['custompdm_a', 'custompdm_b']
OPT = '-O0 -ggdb -fomit-frame-pointer -falign-functions=16 -fsingle-precision-constant -fstack-usage -fcallgraph-info=su'
FRAME, REGS, ALIGN, THREAD = 104, 100, 4, 80             # exception frame with FPU, __port_switch push, stack alignment, thread_t
LIB = {'__aeabi_uldivmod': 48, 'memcpy': 16, 'memset': 16, '__popcountsi2': 8}        # no frame record: libgcc / newlib
# who calls through a pointer -> what it can reach (regex on the mangled name)
CALLS = {r'chVTDoTickI$': [r'__sch_wakeup$'], r'pwm_lld_serve_interrupt$': [r'pwmOut\d+(pcb|ccb|cb)'],
         r'Vector(58|5C|60|64|68|9C|E0)$': [r'PwmEdgeCb'], r'CanCyclicTxThreadPv$': [r'TxMsg\d+', r'_ZL?\d*TxMsg'],
         r'hal_usb|_usb_|usb_lld_serve|otg_\w+_handler|Vector14C$': [r'usb_event', r'get_descriptor', r'sof_handler', r'sduRequestsHook$', r'sduDataTransmitted$', r'sduDataReceived$', r'sduInterruptTransmitted$'],
         r'adc_lld_serve|Vector(5[CF]|12\w|[67]\w|8[048])$': [r'adc_lld_serve_interrupt$', r'i2c_lld_serve_(rx|tx)_end_irq$'],
         r'Keypad|ThreadPv$|ThreadC': [r'N\d+(Blink|Grayhill)\w*(Get|Check|Build|Set|Start)\w*'], r'SafetyBoot': [r'GetBattVolt']}
THREADS = {'Device': r'12DeviceThread4mainEv$', 'Slow': r'10SlowThread4mainEv$', 'CanRx': r'11CanRxThreadPv$', 'CanTx': r'11CanTxThreadPv$',
           'CanCyclicTx': r'17CanCyclicTxThreadPv$', 'Keypad': r'12KeypadThreadPv$', 'Param': r'11ParamThreadPv$', 'UsbRx': r'11UsbRxThreadPv$',
           'UsbTx': r'11UsbTxThreadPv$', 'main': r'^main$'}
LEVELS = {'I2C': r'Vector(BC|C0)$|i2c_lld_serve_(rx|tx)_end_irq$', 'inputs / ADC': r'Vector(58|5C|60|64|68|9C|E0|88)$|adc_lld_serve_rx_interrupt$', 'PWM timers': r'Vector(A0|A4|A8|B4|B8|EC|F0|108)$',
          'clock': r'VectorB0$', 'CAN': r'Vector(8C|90|94|98)$', 'USB': r'Vector14C$'}  # lowest number first = highest priority (mcuconf.h)

def load(folder):
    su, E, name = {'__port_switch': REGS, **LIB}, collections.defaultdict(set), {}
    for f in glob.glob(folder + '/**/*.ci', recursive=True):
        t = open(f, errors='replace').read()
        for k, l in re.findall(r'node: \{ title: "([^"]+)" label: "([^"]*)"', t):
            b = re.search(r'(\d+) bytes \((\w+)', l); name.setdefault(k, l.split('\\n')[0])
            if b: su[k] = int(b[1]); name[k] = l.split('\\n')[0]
        for a, b in re.findall(r'edge: \{ sourcename: "([^"]+)" targetname: "([^"]+)"', t): E[a].add(b)
    for src, pats in CALLS.items():
        for k in [k for k in E if re.search(src, k) and '__indirect_call' in E[k]]:
            hit = {t for t in su if any(re.search(p, t) for p in pats)} - {k}
            if hit: E[k] = (E[k] - {'__indirect_call'}) | hit
    return su, E, name

def check(board):
    tmp = tempfile.mkdtemp(prefix='stackcheck-'); d = os.path.join(tmp, 'firmware')
    shutil.copytree(FW, d, ignore=shutil.ignore_patterns('ChibiOS', 'build', '.dep', '__pycache__')); os.symlink(CHIBI, os.path.join(d, 'ChibiOS'))
    p = subprocess.run(['make', f'-j{os.cpu_count()}', f'BOARD={board}', 'UNIT=1', 'USE_LTO=no', f'USE_OPT={OPT}'], cwd=d, capture_output=True, text=True)
    if p.returncode: sys.exit(p.stdout[-2000:] + p.stderr[-2000:])
    su, E, name = load(d); elf = glob.glob(d + '/build/*.elf')[0]; sym = {}
    for ln in subprocess.run(['arm-none-eabi-nm', '-SC', elf], capture_output=True, text=True).stdout.splitlines():
        f = ln.split(' ', 3)
        if len(f) == 4: sym[f[3]] = int(f[1], 16)
        elif len(f) == 3: sym.setdefault('@' + f[2], int(f[0], 16))
    shutil.rmtree(tmp); unknown = set()
    def locked(k):
        n = name.get(k, k).split('(')[0].split()[-1].lstrip('*')
        if n in ('chVTDoTickI', 'osalOsTimerHandlerI', 'chSysTimerHandlerI'): return False        # unlocks around the callback
        return bool(re.search(r'^(ch|osal|i2c|can|adc|usb|sdu|st|ob|ib|iq|oq).*[a-z0-9](I|S)$|^vt_|^__sch_ready|^ch_|ThdEnqueue', n))
    def deepest(k, free, memo, stack=()):
        if k in stack: return 0, []
        if free and locked(k): return 0, []
        if k in memo: return memo[k]
        if k == '__indirect_call': unknown.add(name.get(stack[-1], stack[-1]))
        best = max((deepest(c, free, memo, stack + (k,)) for c in E.get(k, ())), key=lambda r: r[0], default=(0, []))
        memo[k] = (su.get(k, 0) + best[0], [f'{name.get(k, k)[:60]} {su.get(k, 0)}'] + best[1]); return memo[k]
    def top(pat, free): return max((deepest(k, free, {}) for k in su if re.search(pat, k)), key=lambda r: r[0], default=(0, []))
    bad = 0; print(f'--- {board}')
    for n, pat in THREADS.items():
        if n == 'main': size = sym['@__process_stack_end__'] - sym['@__process_stack_base__']
        elif n in ('Device', 'Slow'): size = sym[n.lower() + 'Thread'] - 48 - THREAD                # C++ object around the working area
        else: size = sym[f'wa{n}Thread'] - THREAD
        a, pa = top(pat, False); b, pb = top(pat, True); b += 2 * (FRAME + ALIGN) + su['chSchDoPreemption'] + REGS
        need, path = (a, pa) if a >= b else (b, pb + ['... preempted']); ok = need <= size; bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {n} thread: needs at most {need} of {size} bytes" + ('' if ok else '\n   ' + ' > '.join(path)))
    need = 0; parts = []
    for i, (n, pat) in enumerate(LEVELS.items()):
        v = top(pat, i > 0)[0] + (FRAME + ALIGN if i else 0); need += v; parts.append(f'{n} {v}')
    size = sym['@__main_stack_end__'] - sym['@__main_stack_base__']; ok = need <= size; bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} interrupts, all {len(LEVELS)} priority levels nested at their worst moment: {need} of {size} bytes ({', '.join(parts)})")
    print('   calls through a pointer left out:', ', '.join(sorted(unknown)) or 'none'); return bad
bad = sum(check(b) for b in BOARDS); print('stack check:', 'FAIL' if bad else 'PASS'); sys.exit(1 if bad else 0)
