// 파이썬 일꾼 — 코드 편집기의 코드를 화면과 떨어진 곳에서 한 번 돌리고 끝난다. 자기만의 CSP 로 내려가 /py/ 밖으로는 아무것도 주고받지 못한다.
import { loadPyodide } from "/py/pyodide.mjs";
const 돌림 = String.raw`
import sys, types, math, json, traceback

def _줄(e):
    if isinstance(e, SyntaxError) and e.filename in ('코드', '시험', '적용'):
        return e.filename, e.lineno
    쓸 = [f for f in traceback.extract_tb(e.__traceback__) if f.filename in ('코드', '시험', '적용')]
    return (쓸[-1].filename, 쓸[-1].lineno) if 쓸 else (None, None)

def _오류(e, 칸):
    곳, 줄 = _줄(e)
    return {'칸': 곳 or 칸, '줄': 줄, '말': f'{type(e).__name__}: {e}'[:600]}

def _수들(v):
    if hasattr(v, 'tolist'): v = v.tolist()
    if isinstance(v, (int, float)) : v = [v]
    if not isinstance(v, (list, tuple)): return None
    답 = []
    for x in v:
        if hasattr(x, 'item'): x = x.item()
        if not isinstance(x, (int, float)): return None
        try: x = float(x)
        except OverflowError: return None
        답.append(x if math.isfinite(x) else None)
    return 답[:20000]

def _돌림(글):
    d = json.loads(글); 모듈 = types.ModuleType('전략'); sys.modules['전략'] = 모듈; ns = 모듈.__dict__; r = {'시험': None, '결과': None, '예측': None, '오류': None}
    ns['자료'], ns['값'] = d['자료'], d['값']
    칸 = '코드'
    try:
        exec(compile(d['코드'], '코드', 'exec'), ns)
        칸 = '시험'
        if d['시험'].strip():
            exec(compile(d['시험'], '시험', 'exec'), ns)
            if callable(ns.get('시험')):
                답 = ns['시험']()
                r['시험'] = [bool(x) for x in (답 if isinstance(답, (list, tuple)) else [답])][:500]
        칸 = '적용'
        if d['적용'].strip():
            ns.pop('결과', None); ns.pop('예측', None)
            exec(compile(d['적용'], '적용', 'exec'), ns)
            r['결과'], r['예측'] = _수들(ns.get('결과')), _수들(ns.get('예측'))
    except BaseException as e:
        r['오류'] = _오류(e, 칸)
    return json.dumps(r, ensure_ascii=False)
`;
let 나온 = "", 잘림 = false;
const 적기 = (t) => { if (나온.length < 20000) 나온 += t + "\n"; else 잘림 = true; };
const 준비 = (async () => {
  const 틀글 = fetch("/py/frame.py").then((r) => r.text()), p = await loadPyodide({ indexURL: "/py/", stdout: 적기, stderr: 적기 });
  p.FS.mkdirTree("/lib/판/틀"); p.FS.writeFile("/lib/판/틀/__init__.py", ""); p.FS.writeFile("/lib/판/틀/판정뼈대.py", await 틀글); p.runPython("import sys; sys.path.append('/lib/판')"); p.runPython(돌림);
  postMessage({ 준비: true }); return p;
})();
준비.catch((e) => postMessage({ 못함: String(e?.message || e).slice(0, 300) }));
onmessage = async (e) => {
  const p = await 준비;
  try {
    if (/\bnumpy\b/.test(e.data.코드 + e.data.시험 + e.data.적용)) { const b = await (await fetch("/py/numpy.zip")).arrayBuffer(); p.FS.mkdirTree("/lib/넘"); p.unpackArchive(b, "zip", { extractDir: "/lib/넘" }); p.runPython("import sys; sys.path.append('/lib/넘')"); }
    postMessage({ 시작: true });
    const f = p.globals.get("_돌림"), 답 = JSON.parse(f(JSON.stringify(e.data))); postMessage({ 끝: true, 답, 나온: 나온 + (잘림 ? "… 출력이 길어 여기서 줄였습니다" : "") });
  } catch (x) { postMessage({ 끝: true, 답: { 시험: null, 결과: null, 예측: null, 오류: { 칸: "코드", 줄: null, 말: String(x?.message || x).slice(-600) } }, 나온 }); }
};
