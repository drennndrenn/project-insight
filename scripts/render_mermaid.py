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
    mermaid.initialize({
        startOnLoad: false, securityLevel: 'strict', htmlLabels: false, suppressErrorRendering: true,
        theme: 'base',
        themeVariables: {
            fontFamily: 'system-ui, sans-serif', fontSize: '16px', background: '#ffffff',
            primaryColor: '#eaf2fa', primaryTextColor: '#172b41', primaryBorderColor: '#526c87',
            secondaryColor: '#e6f4ef', tertiaryColor: '#f1f4f8', textColor: '#172b41',
            lineColor: '#52657b', edgeLabelBackground: '#ffffff',
            clusterBkg: '#f6f8fc', clusterBorder: '#73849b',
            actorBkg: '#eaf2fa', actorBorder: '#526c87', actorTextColor: '#172b41',
            signalColor: '#52657b', signalTextColor: '#172b41',
            activationBkgColor: '#d6e9f8', activationBorderColor: '#526c87',
            noteBkgColor: '#fff3d5', noteBorderColor: '#8c691e', noteTextColor: '#382b13',
        },
        flowchart: {htmlLabels: false, nodeSpacing: 38, rankSpacing: 54, wrappingWidth: 220, diagramPadding: 24},
        sequence: {actorMargin: 96, messageMargin: 44, mirrorActors: false, wrap: true},
        themeCSS: '.edgeLabel rect { fill: #fff !important; opacity: 1 !important; ' +
                  'stroke: #fff; stroke-width: 4px; stroke-linejoin: round; } ' +
                  '.messageText { paint-order: stroke; stroke: #fff !important; ' +
                  'stroke-width: 4px; stroke-linejoin: round; }',
    });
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
    // Keep a single detailed view. Use up to 2x density while it fits the raster budget.
    const padding = 24;
    const maxSide = 8192;
    const maxPixels = 16000000;
    const paddedWidth = box[2] + 2 * padding;
    const paddedHeight = box[3] + 2 * padding;
    const scale = Math.max(1, Math.min(2, (maxSide - 2) / Math.max(paddedWidth, paddedHeight),
        Math.sqrt(maxPixels / ((paddedWidth + 2) * (paddedHeight + 2)))));
    const margin = Math.floor(padding * scale);
    const width = Math.ceil(box[2] * scale);
    const height = Math.ceil(box[3] * scale);
    const canvasWidth = width + 2 * margin;
    const canvasHeight = height + 2 * margin;
    if (canvasWidth > maxSide || canvasHeight > maxSide || canvasWidth * canvasHeight > maxPixels) {
        throw new RangeError('Diagram exceeds the local raster size limit');
    }
    element.setAttribute('width', width);
    element.setAttribute('height', height);
    element.style.removeProperty('max-width');
    const img = new Image();
    img.src = 'data:image/svg+xml;base64,' + encode(new XMLSerializer().serializeToString(element));
    await img.decode();
    const canvas = document.createElement('canvas');
    canvas.width = canvasWidth;
    canvas.height = canvasHeight;
    const context = canvas.getContext('2d');
    context.fillStyle = '#ffffff';
    context.fillRect(0, 0, canvasWidth, canvasHeight);
    context.drawImage(img, margin, margin);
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
        if category == "RangeError":
            raise ValueError("The diagram exceeds the local PNG size limit. Preserve the complete Mermaid source as fallback or use SVG when requested.")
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
