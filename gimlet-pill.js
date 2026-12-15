// Draws the status dot and nonzero job counts with play/hourglass symbols.
// Usage: osascript -l JavaScript gimlet-pill.js <running> <waiting> <dot #hex> <text #hex> <out.png>
ObjC.import('AppKit');

function run(argv) {
    const [running, waiting] = argv.slice(0, 2).map(Number);
    const [dot, fg, out] = argv.slice(2);
    const color = (hex, alpha) => {
        const n = parseInt(hex.slice(1), 16);
        return $.NSColor.colorWithSRGBRedGreenBlueAlpha((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, alpha);
    };

    const font = $.NSFont.monospacedDigitSystemFontOfSizeWeight(11, 0.23);  // medium
    const attrs = $.NSMutableDictionary.dictionary;
    attrs.setObjectForKey(font, 'NSFont');  // NSFontAttributeName
    attrs.setObjectForKey(color(fg, 1), 'NSColor');  // NSForegroundColorAttributeName
    const label = n => $.NSString.alloc.initWithUTF8String(String(n));
    const size = n => label(n).sizeWithAttributes(attrs);

    const h = 16, dotSize = 7, pad = 6, gap = 12, scale = 2;
    const runningWidth = running ? 7 + 3 + size(running).width : 0;
    const waitingWidth = waiting ? 6.5 + 3 + size(waiting).width : 0;
    const w = (running || waiting) ? Math.ceil(pad + dotSize + gap + runningWidth +
        ((running && waiting) ? gap : 0) + waitingWidth + pad) : h;

    // Drawn at 2x for Retina; setSize makes it show at w x h points.
    const rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
        null, w * scale, h * scale, 8, 4, true, false, $.NSDeviceRGBColorSpace, 0, 0);
    rep.setSize($.NSMakeSize(w, h));
    $.NSGraphicsContext.saveGraphicsState;
    $.NSGraphicsContext.setCurrentContext($.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep));

    const pill = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(
        $.NSMakeRect(0.5, 0.5, w - 1, h - 1), (h - 1) / 2, (h - 1) / 2);
    color(fg, 0.1).setFill;
    pill.fill;
    color(fg, 0.4).setStroke;
    pill.setLineWidth(1);
    pill.stroke;

    color(dot, 1).setFill;
    const dotX = (running || waiting) ? pad : (h - dotSize) / 2;
    $.NSBezierPath.bezierPathWithOvalInRect($.NSMakeRect(dotX, (h - dotSize) / 2, dotSize, dotSize)).fill;

    const drawPath = (points, width, filled = false) => {
        const path = $.NSBezierPath.bezierPath;
        path.moveToPoint($.NSMakePoint(points[0][0], points[0][1]));
        points.slice(1).forEach(p => path.lineToPoint($.NSMakePoint(p[0], p[1])));
        if (filled) {
            path.closePath;
            color('#8E8E93', 1).setFill;
            path.fill;
        }
        color(filled ? '#8E8E93' : fg, filled ? 1 : 0.35).setStroke;
        path.setLineWidth(width);
        path.setLineJoinStyle(1);
        path.stroke;
    };
    const count = (n, x) => label(n).drawAtPointWithAttributes($.NSMakePoint(x, (h - size(n).height) / 2), attrs);
    if (running || waiting) drawPath([[19, 3.5], [19, 12.5]], 0.75);
    let cursor = pad + dotSize + gap;
    if (running) {
        drawPath([[cursor, 12], [cursor + 7, 8], [cursor, 4]], 1, true);
        count(running, cursor + 10);
        cursor += runningWidth;
    }
    if (running && waiting) {
        drawPath([[cursor + 6, 3.5], [cursor + 6, 12.5]], 0.75);
        cursor += gap;
    }
    if (waiting) {
        drawPath([[cursor, 12.5], [cursor + 6.5, 12.5], [cursor + 6.5, 11], [cursor + 3.25, 8],
            [cursor + 6.5, 5], [cursor + 6.5, 3.5], [cursor, 3.5], [cursor, 5], [cursor + 3.25, 8], [cursor, 11]], 0.85, true);
        count(waiting, cursor + 9.5);
    }

    $.NSGraphicsContext.restoreGraphicsState;
    rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(out, true);
}
