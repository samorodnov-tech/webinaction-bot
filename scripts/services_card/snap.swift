import AppKit
import WebKit

let args = CommandLine.arguments
let input = URL(fileURLWithPath: args[1])
let output = URL(fileURLWithPath: args[2])
let size = NSRect(x: 0, y: 0, width: 1280, height: 720)

class Delegate: NSObject, WKNavigationDelegate {
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
            let config = WKSnapshotConfiguration()
            config.rect = size
            config.snapshotWidth = 2560
            webView.takeSnapshot(with: config) { image, error in
                guard let image = image,
                      let tiff = image.tiffRepresentation,
                      let rep = NSBitmapImageRep(data: tiff),
                      let png = rep.representation(using: .png, properties: [:]) else {
                    print("error: \(String(describing: error))"); exit(1)
                }
                try! png.write(to: output)
                print("saved", rep.pixelsWide, rep.pixelsHigh)
                exit(0)
            }
        }
    }
}

let app = NSApplication.shared
let window = NSWindow(contentRect: size, styleMask: [.borderless], backing: .buffered, defer: false)
let webView = WKWebView(frame: size)
let delegate = Delegate()
webView.navigationDelegate = delegate
window.contentView = webView
webView.loadFileURL(input, allowingReadAccessTo: input.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 20) { print("timeout"); exit(2) }
app.run()
