"""Render sanitized Mermaid with an existing local browser and Mermaid bundle."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True

from artifacts import artifact_blob

PAGE = r"""<!doctype html>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src file: 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:">
<script src="bundle.js"></script>
<pre id="result"></pre>
<script>
const request = REQUEST;
const result = document.getElementById('result');
const encode = text => {
    const bytes = new TextEncoder().encode(text);
    let binary = '';
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return btoa(binary);
};
async function draw() {
    mermaid.initialize({startOnLoad: false, securityLevel: 'strict', htmlLabels: false,
                        suppressErrorRendering: true, flowchart: {htmlLabels: false}});
    const {svg} = await mermaid.render('insight-diagram', request.source);
    if (request.format === 'svg') {
        result.textContent = encode(svg);
        return;
    }
    const dom = new DOMParser().parseFromString(svg, 'image/svg+xml');
    const element = dom.documentElement;
    const box = (element.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
    if (box.length !== 4 || !box.every(Number.isFinite) || box[2] <= 0 || box[3] <= 0) {
        throw new Error('Mermaid did not report a usable drawing size');
    }
    const width = Math.ceil(box[2]), height = Math.ceil(box[3]);
    if (width > 8192 || height > 8192 || width * height > 16000000) {
        throw new Error('Diagram exceeds the local raster size limit');
    }
    element.setAttribute('width', width);
    element.setAttribute('height', height);
    element.style.removeProperty('max-width');
    const img = new Image();
    img.src = 'data:image/svg+xml;base64,' + encode(new XMLSerializer().serializeToString(element));
    await img.decode();
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    canvas.getContext('2d').drawImage(img, 0, 0);
    result.textContent = canvas.toDataURL('image/png').split(',')[1];
}
draw().catch(error => { result.textContent = 'ERROR:' + encode(String(error)); });
</script>
"""


def render(payload):
    import base64

    kind = payload.get("format")
    if kind not in {"svg", "png"}:
        raise ValueError("Local browser rendering needs svg or png format.")
    source = payload.get("source")
    artifact_blob("diagram.mmd", source, "diagram")
    browser, bundle = (Path(payload[key]) for key in ("browser", "bundle"))
    if any(not path.is_absolute() or not path.is_file() for path in (browser, bundle)):
        raise ValueError("Use existing absolute paths for the permitted local browser and Mermaid bundle.")
    data = json.dumps({"source": source, "format": kind}, ensure_ascii=True).replace("<", "\\u003c")
    with TemporaryDirectory(prefix="project-insight-render-") as temporary:
        root = Path(temporary)
        page = root / "index.html"
        page.write_text(PAGE.replace("REQUEST", data), encoding="utf-8")
        shutil.copyfile(bundle, root / "bundle.js")
        process = subprocess.run(
            [str(browser), "--headless", "--no-first-run", "--disable-background-networking",
             "--disable-component-update", "--disable-extensions", "--disable-sync",
             "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={root / 'profile'}",
             "--dump-dom", "--virtual-time-budget=5000", page.as_uri()],
            capture_output=True, timeout=30,
        )
    marker = re.search(rb'<pre id="result">(ERROR:)?([A-Za-z0-9+/=]+)</pre>', process.stdout)
    if process.returncode or not marker:
        raise ValueError("The local browser could not render this Mermaid source. Preserve the source as fallback.")
    encoded = marker.group(2).decode()
    if marker.group(1):
        category = base64.b64decode(encoded).decode().partition(":")[0]
        error = category if category in {"TypeError", "SecurityError", "EncodingError"} else "syntax or rendering error"
        raise ValueError(f"Browser rendering failed ({error}). Preserve the Mermaid source as fallback.")
    content = {"base64": encoded} if kind == "png" else base64.b64decode(encoded).decode()
    artifact_blob(f"diagram.{kind}", content, "diagram")
    return content


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        output = {"ok": True, "artifact": render(payload)}
        code = 0
    except (ValueError, TypeError, AttributeError, OSError, KeyError, subprocess.TimeoutExpired) as error:
        output = {"ok": False, "error": str(error)}
        code = 2
    sys.stdout.buffer.write((json.dumps(output) + "\n").encode())
    return code


if __name__ == "__main__":
    raise SystemExit(main())
