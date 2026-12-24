"""Usage: python visualizer.py program.txt   ->  writes and opens program_trace.html"""

import json
import sys
import webbrowser
from pathlib import Path

from lexer_and_parser import lexer, Parser
from stack_machine import Execution

MAX_STEPS = 5000  # stops infinite loops


class VMError(Exception):
    pass


class Tracer(Execution):
    """Runs your machine unchanged, saving a snapshot after every instruction."""

    def __init__(self, instructions, size):
        self.trace, self.halted = [], False
        super().__init__(instructions, size)  # calls execute()

    def error(self, msg, code=None):
        raise VMError(msg)

    def quit(self):  # HALT: don't print or exit
        self.halted = True

    def snapshot(self, text, line, error=None):
        used = [i for i, v in enumerate(self.address) if v != "NaN"]
        top = max(used + [self.SP - 1]) + 1
        self.trace.append(
            {
                "text": text,
                "line": line,
                "error": error,
                "sp": self.SP,
                "stack": [None if v == "NaN" else str(v) for v in self.address[:top]],
                "vars": {
                    f"@a{i}": str(v) for i, v in enumerate(self.variables) if v != "NaN"
                },
                "calls": [
                    self.parsed_instructions[r - 1][0]
                    for r in self.call_stack[: self.call_SP]
                ],
            }
        )

    def execute(self):
        self.snapshot("start", 0)
        while self.PC < self.no_of_instructions and not self.halted:
            line, op, arg = self.parsed_instructions[self.PC]
            self.PC += 1
            if op in ("label", "STACK_SIZE"):
                continue
            shown = f"{arg:g}" if isinstance(arg, float) else arg
            text = op if arg is None else f"{op} {shown}"
            if len(self.trace) > MAX_STEPS:
                self.snapshot(
                    text, line, f"Stopped after {MAX_STEPS} steps (infinite loop?)"
                )
                return
            try:
                getattr(self, op)(*(() if arg is None else (arg,)))
            except Exception as e:
                self.snapshot(text, line, f"{type(e).__name__}: {e}")
                return
            self.snapshot(text, line)


PAGE = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stack trace</title>
<style>
:root{--bg:#eef1f4;--fg:#17212b;--card:#fff;--mute:#6b7885;--hi:#ffd866;--new:#8fe0c0;--bad:#c0392b}
@media(prefers-color-scheme:dark){:root{--bg:#141b24;--fg:#e8edf2;--card:#1f2935;--mute:#94a3b3;--hi:#7a6112;--new:#17664a;--bad:#ff8577}}
body{margin:0 auto;max-width:960px;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.5 ui-monospace,Menlo,Consolas,monospace}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px}
section{background:var(--card);border-radius:6px;padding:12px;max-height:65vh;overflow:auto}
h2{font-size:14px;margin:0 0 8px}
.cur{background:var(--hi)}
#code div{white-space:pre}
.slot{display:flex;gap:8px;margin-top:-2px}
.slot i{width:3em;text-align:right;color:var(--mute);font-style:normal}
.slot b{flex:1;border:2px solid var(--fg);text-align:center;min-height:1.6em}
.slot span{width:4em}
.free b{border-style:dashed;border-color:var(--mute)}
.changed b{background:var(--new)}
nav{display:flex;gap:8px;margin:12px 0}
button{font:inherit;padding:4px 12px}
input{flex:1}
#status{min-height:1.5em}
.err{color:var(--bad);font-weight:bold}
</style>
<div id="status" aria-live="polite"></div>
<nav><button id="prev">Back</button><button id="next">Step</button><button id="play">Play</button>
<input id="range" type="range" min="0" value="0" aria-label="Step"></nav>
<main><section><h2>Program</h2><div id="code"></div></section>
<section><h2>Stack</h2><div id="stack"></div></section>
<section><h2>Variables</h2><div id="vars"></div><h2>Call stack</h2><div id="calls"></div></section></main>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id);
const el = (tag, text, cls) => Object.assign(document.createElement(tag), {textContent: text, className: cls || ""});
let n = 0, timer = null;
$("range").max = D.trace.length - 1;
D.source.forEach((s, i) => $("code").append(el("div", String(i + 1).padStart(3) + "  " + s)));

function show(k) {
  n = Math.max(0, Math.min(k, D.trace.length - 1));
  const t = D.trace[n], p = D.trace[n - 1] || t;
  $("range").value = n;
  $("status").textContent = `Step ${n} of ${D.trace.length - 1}: ${t.text}` + (t.error ? ` | ${t.error}` : "");
  $("status").className = t.error ? "err" : "";
  [...$("code").children].forEach((c, i) => c.className = i + 1 === t.line ? "cur" : "");
  document.querySelector(".cur")?.scrollIntoView({block: "nearest"});

  // Highest address on top. Small stacks show every slot; big ones only what's in use.
  const rows = D.size <= 32 ? D.size : Math.min(D.size, Math.max(t.stack.length, t.sp) + 3);
  $("stack").replaceChildren();
  for (let i = rows - 1; i >= 0; i--) {
    const v = t.stack[i] ?? null;
    const row = el("div", "", "slot" + (i >= t.sp ? " free" : "") + (v !== (p.stack[i] ?? null) ? " changed" : ""));
    row.append(el("i", i), el("b", v ?? ""), el("span", i === t.sp - 1 ? "← top" : ""));
    $("stack").append(row);
  }
  const vars = Object.entries(t.vars);
  $("vars").replaceChildren(...(vars.length ? vars.map(([k, v]) =>
    el("div", `${k} = ${v}`, p.vars[k] !== v ? "cur" : "")) : [el("div", "None set")]));
  $("calls").replaceChildren(...(t.calls.length ? [...t.calls].reverse().map(l =>
    el("div", "return to after line " + l)) : [el("div", "Empty")]));
}
function stop() { clearInterval(timer); timer = null; $("play").textContent = "Play"; }
$("prev").onclick = () => { stop(); show(n - 1); };
$("next").onclick = () => { stop(); show(n + 1); };
$("range").oninput = e => { stop(); show(+e.target.value); };
$("play").onclick = () => {
  if (timer) return stop();
  if (n === D.trace.length - 1) show(0);
  $("play").textContent = "Pause";
  timer = setInterval(() => { show(n + 1); if (n === D.trace.length - 1) stop(); }, 500);
};
document.onkeydown = e => {
  if (e.target.id === "range") return;
  if (e.key === "ArrowRight") $("next").click();
  if (e.key === "ArrowLeft") $("prev").click();
};
show(0);
</script>
"""


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python visualizer.py program.txt")
    path = Path(sys.argv[1])
    instructions = Parser(lexer(str(path))).parse()
    size = instructions[0][2]
    try:
        vm = Tracer(instructions, size)
    except VMError as e:
        sys.exit(f"Error: {e}")
    data = {"source": path.read_text().splitlines(), "size": size, "trace": vm.trace}
    out_dir = path.parent / "visualizations"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{path.stem}_trace.html"
    out.write_text(
        PAGE.replace("__DATA__", json.dumps(data).replace("<", "\\u003c")),
        encoding="utf-8",
    )
    print(f"Wrote {out}")
    webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
