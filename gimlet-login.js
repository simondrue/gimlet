// SSH askpass UI. Prints only the answer; exits with 2 on Cancel.
ObjC.import('AppKit');
ObjC.import('stdlib');

function run(argv) {
    const [account, prompt, hint] = argv;
    $.NSApplication.sharedApplication;
    $.NSApp.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
    $.NSApp.activateIgnoringOtherApps(true);

    const alert = $.NSAlert.alloc.init;
    alert.messageText = 'Log in to GenomeDK';
    alert.informativeText = account + '\n\n' + prompt;
    alert.addButtonWithTitle(hint === 'confirm' ? 'Yes' : hint === 'none' ? 'OK' : 'Submit');
    alert.addButtonWithTitle('Cancel');

    let field;
    if (hint !== 'confirm' && hint !== 'none') {
        field = $.NSSecureTextField.alloc.initWithFrame($.NSMakeRect(0, 0, 320, 24));
        alert.accessoryView = field;
        alert.layout;
        alert.window.initialFirstResponder = field;
    }
    if (alert.runModal !== $.NSAlertFirstButtonReturn) $.exit(2);
    return field ? field.stringValue.js : hint === 'confirm' ? 'yes' : '';
}
