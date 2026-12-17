// Draws the status icon and nonzero job counts with play/hourglass symbols.
// Usage: osascript -l JavaScript gimlet-pill.js <running> <waiting> <status> <text #hex> <out.png>
ObjC.import('AppKit');

function run(argv) {
    const [running, waiting] = argv.slice(0, 2).map(Number);
    const [status, fg, out] = argv.slice(2);
    const color = (hex, alpha) => {
        const n = parseInt(hex.slice(1), 16);
        return $.NSColor.colorWithSRGBRedGreenBlueAlpha((n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, alpha);
    };

    const textAlpha = 0.85;  // numbers and check: softer than pure black or white
    const font = $.NSFont.monospacedDigitSystemFontOfSizeWeight(11, 0.23);  // medium
    const attrs = $.NSMutableDictionary.dictionary;
    attrs.setObjectForKey(font, 'NSFont');  // NSFontAttributeName
    attrs.setObjectForKey(color(fg, textAlpha), 'NSColor');  // NSForegroundColorAttributeName
    const label = n => $.NSString.alloc.initWithUTF8String(String(n));
    const size = n => label(n).sizeWithAttributes(attrs);

    // Laid out on a 16-unit-high grid, then shown zoomed to 18 points.
    const folder = status === 'mounted' || status === 'unmounted';
    const h = 16, iconSize = folder ? 18.85 : 7, pad = 6, gap = 12, zoom = 1.125, scale = 2 * zoom;
    const runningWidth = running ? 7 + 3 + size(running).width : 0;
    const waitingWidth = waiting ? 6.5 + 3 + size(waiting).width : 0;
    const w = (folder || running || waiting) ? Math.ceil((pad + iconSize + ((running || waiting) ? gap : 0) + runningWidth +
        ((running && waiting) ? gap : 0) + waitingWidth + pad) * scale) / scale : h;  // whole pixels

    // Drawn at 2x for Retina; setSize makes it show at the zoomed size in points.
    const rep = $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(
        null, Math.round(w * scale), h * scale, 8, 4, true, false, $.NSDeviceRGBColorSpace, 0, 0);
    rep.setSize($.NSMakeSize(w * zoom, h * zoom));
    $.NSGraphicsContext.saveGraphicsState;
    $.NSGraphicsContext.setCurrentContext($.NSGraphicsContext.graphicsContextWithBitmapImageRep(rep));
    const transform = $.NSAffineTransform.transform;
    transform.scaleBy(zoom);
    transform.concat;

    const pill = $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius(
        $.NSMakeRect(0.5, 0.5, w - 1, h - 1), (h - 1) / 2, (h - 1) / 2);
    color(fg, 0.1).setFill;
    pill.fill;
    color(fg, 0.4).setStroke;
    pill.setLineWidth(1);
    pill.stroke;

    // Grey: nothing to do. Amber: log in or mount. Red: something is wrong.
    const tint = color({login: '#FF9500', unmounted: '#FF9500', offline: '#FF3B30'}[status] || '#8E8E93', 1);
    tint.setFill;
    tint.setStroke;
    const x = (folder || running || waiting) ? pad : (h - iconSize) / 2;
    const icon = $.NSBezierPath.bezierPath;
    if (folder) {
        // Grey folder, corners as [x, y, radius].
        color('#8E8E93', 1).setFill;
        const corners = [[x - 1, 4.5, 1.5], [x - 1, 11.7, 1.5], [x + 3.14, 11.7, 0.7],
            [x + 4.44, 10.4, 0.5], [x + 8, 10.4, 1.5], [x + 8, 4.5, 1.5]];
        icon.moveToPoint($.NSMakePoint(x + 3.5, 4.5));
        corners.forEach(([cx, cy, radius], i) => {
            const next = corners[(i + 1) % corners.length];
            icon.appendBezierPathWithArcFromPointToPointRadius($.NSMakePoint(cx, cy), $.NSMakePoint(next[0], next[1]), radius);
        });
        icon.closePath;
        icon.fill;

        // Beside it a check when mounted, a ring with a gap at the top when not.
        const mark = $.NSBezierPath.bezierPath, mid = x + 15.6;
        if (status === 'mounted') {
            color(fg, textAlpha).setStroke;
            mark.moveToPoint($.NSMakePoint(mid - 2.73, 7.91));
            mark.lineToPoint($.NSMakePoint(mid - 0.88, 5.8));
            mark.lineToPoint($.NSMakePoint(mid + 2.73, 10.38));
        } else {
            mark.appendBezierPathWithArcWithCenterRadiusStartAngleEndAngleClockwise($.NSMakePoint(mid, 8), 3.2, 127, 413, false);
        }
        mark.setLineWidth(1.6);
        mark.setLineCapStyle(1);
        mark.setLineJoinStyle(1);
        mark.stroke;
    } else if (status === 'login') {
        // Padlock.
        $.NSBezierPath.bezierPathWithRoundedRectXRadiusYRadius($.NSMakeRect(x, 3.75, 7, 5.25), 1, 1).fill;
        icon.moveToPoint($.NSMakePoint(x + 1.5, 8.5));
        icon.lineToPoint($.NSMakePoint(x + 1.5, 10));
        icon.appendBezierPathWithArcWithCenterRadiusStartAngleEndAngleClockwise($.NSMakePoint(x + 3.5, 10), 2, 180, 0, true);
        icon.lineToPoint($.NSMakePoint(x + 5.5, 8.5));
        icon.setLineWidth(1.25);
        icon.stroke;
    } else if (status === 'offline') {
        // Triangle. The round-joined stroke softens the corners.
        icon.moveToPoint($.NSMakePoint(x + 3.5, 11.25));
        icon.lineToPoint($.NSMakePoint(x + 7, 5.25));
        icon.lineToPoint($.NSMakePoint(x, 5.25));
        icon.closePath;
        icon.fill;
        icon.setLineWidth(1.5);
        icon.setLineJoinStyle(1);
        icon.stroke;
    } else {
        // Loading: three dots.
        [0, 3.2, 6.4].forEach(dx =>
            $.NSBezierPath.bezierPathWithOvalInRect($.NSMakeRect(x - 0.7 + dx, 7, 2, 2)).fill);
    }

    const separator = x => {
        const line = $.NSBezierPath.bezierPath;
        line.moveToPoint($.NSMakePoint(x, 3.5));
        line.lineToPoint($.NSMakePoint(x, 12.5));
        color(fg, 0.35).setStroke;
        line.setLineWidth(0.75);
        line.stroke;
    };
    // Grey job symbol; the round-joined stroke softens the corners, as on the triangle.
    const symbol = (path, width) => {
        path.closePath;
        color('#8E8E93', 1).setFill;
        color('#8E8E93', 1).setStroke;
        path.setLineWidth(width);
        path.setLineJoinStyle(1);
        path.fill;
        path.stroke;
    };
    const count = (n, x) => label(n).drawAtPointWithAttributes($.NSMakePoint(x, (h - size(n).height) / 2), attrs);
    if (running || waiting) separator(pad + iconSize + gap / 2);
    let cursor = pad + iconSize + gap;
    if (running) {
        const play = $.NSBezierPath.bezierPath;
        play.moveToPoint($.NSMakePoint(cursor + 0.25, 11.75));
        play.lineToPoint($.NSMakePoint(cursor + 6.75, 8));
        play.lineToPoint($.NSMakePoint(cursor + 0.25, 4.25));
        symbol(play, 1.5);
        count(running, cursor + 10);
        cursor += runningWidth;
    }
    if (running && waiting) {
        separator(cursor + 6);
        cursor += gap;
    }
    if (waiting) {
        // Hourglass: an upper and a lower curved bulb that meet at the waist.
        const mid = cursor + 3.25;
        [1, -1].forEach(side => {
            const at = (dx, dy) => $.NSMakePoint(mid + dx, 8 + side * dy);
            const bulb = $.NSBezierPath.bezierPath;
            bulb.moveToPoint(at(-2.95, 4.2));
            bulb.lineToPoint(at(2.95, 4.2));
            bulb.curveToPointControlPoint1ControlPoint2(at(0.3, 0), at(2.95, 1.6), at(0.3, 1.6));
            bulb.lineToPoint(at(-0.3, 0));
            bulb.curveToPointControlPoint1ControlPoint2(at(-2.95, 4.2), at(-0.3, 1.6), at(-2.95, 1.6));
            symbol(bulb, 1.2);
        });
        count(waiting, cursor + 9.5);
    }

    $.NSGraphicsContext.restoreGraphicsState;
    rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(out, true);
}
