// A small form: one window with labeled fields, for the custom order, the settings and the login prompts.
// Usage: osascript -l JavaScript gimlet-form.js <title> <emoji> <ok button> <extra button> <text> \
//            [<label> <value> <hint> ...]
// The hint "hidden" makes a password field. Prints the field values joined by "|" on OK; exits with
// 2 on Cancel, 3 on the extra button (left out when empty). osascript itself exits with 1 on errors.
ObjC.import('AppKit');
ObjC.import('stdlib');

function run(argv) {
    const [title, emoji, ok, extra, text, ...rest] = argv;
    const rows = [];
    for (let i = 0; i < rest.length; i += 3) rows.push(rest.slice(i, i + 3));
    // Brings the window to the front, even when run from the menu bar.
    $.NSApplication.sharedApplication;
    $.NSApp.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    $.NSApp.activateIgnoringOtherApps(true);

    const alert = $.NSAlert.alloc.init;
    alert.messageText = title;
    alert.informativeText = text;
    // The emoji as the icon, in place of the app's.
    const icon = $.NSImage.alloc.initWithSize($.NSMakeSize(64, 64));
    const attrs = $.NSMutableDictionary.dictionary;
    attrs.setObjectForKey($.NSFont.systemFontOfSize(52), 'NSFont');  // NSFontAttributeName
    icon.lockFocus;
    $.NSString.alloc.initWithUTF8String(emoji).drawAtPointWithAttributes($.NSMakePoint(0, 0), attrs);
    icon.unlockFocus;
    alert.icon = icon;
    alert.addButtonWithTitle(ok);
    alert.addButtonWithTitle('Cancel');
    if (extra) alert.addButtonWithTitle(extra);

    const rowH = 30, labelW = 90, fieldW = 170, w = 340;
    const view = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, w, rows.length * rowH));
    const fields = rows.map(([label, value, unit], i) => {
        const y = (rows.length - 1 - i) * rowH;
        const name = $.NSTextField.labelWithString(label);
        name.frame = $.NSMakeRect(0, y + 3, labelW, 20);
        const field = (unit === 'hidden' ? $.NSSecureTextField : $.NSTextField).alloc.initWithFrame($.NSMakeRect(labelW + 5, y, fieldW, 24));
        field.stringValue = value;
        const hint = $.NSTextField.labelWithString(unit);
        hint.frame = $.NSMakeRect(labelW + fieldW + 12, y + 3, w - labelW - fieldW - 12, 20);
        hint.textColor = $.NSColor.secondaryLabelColor;
        [name, field, hint].forEach(v => view.addSubview(v));
        return field;
    });
    // Tab moves down the fields.
    fields.forEach((f, i) => f.nextKeyView = fields[(i + 1) % fields.length]);
    if (fields.length) {
        alert.accessoryView = view;
        alert.layout;
        alert.window.initialFirstResponder = fields[0];
    }

    const button = alert.runModal;
    if (button === $.NSAlertSecondButtonReturn) $.exit(2);
    if (button === $.NSAlertThirdButtonReturn) $.exit(3);
    return fields.map((f, i) => rows[i][2] === 'hidden' ? f.stringValue.js : f.stringValue.js.trim()).join('|');
}
