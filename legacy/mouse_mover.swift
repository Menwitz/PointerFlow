import Foundation
import CoreGraphics
import ApplicationServices

let interval: TimeInterval = 2
let moveDistance: CGFloat = 200

func trusted() -> Bool {
    let prompt = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
    return AXIsProcessTrustedWithOptions([prompt: true] as CFDictionary)
}

print("Accessibility trusted:", trusted())
print("Running. Press Ctrl+C to stop.")

var toggle = false

while true {
    guard let event = CGEvent(source: nil) else {
        print("Could not read mouse event")
        Thread.sleep(forTimeInterval: interval)
        continue
    }

    let current = event.location

    let next = CGPoint(
        x: current.x + (toggle ? moveDistance : -moveDistance),
        y: current.y
    )

    print("Before:", current, " -> Moving to:", next)

    CGWarpMouseCursorPosition(next)
    CGAssociateMouseAndMouseCursorPosition(boolean_t(1))

    let movedEvent = CGEvent(
        mouseEventSource: nil,
        mouseType: .mouseMoved,
        mouseCursorPosition: next,
        mouseButton: .left
    )

    movedEvent?.post(tap: .cghidEventTap)

    Thread.sleep(forTimeInterval: 0.2)

    let after = CGEvent(source: nil)?.location ?? CGPoint.zero
    print("After:", after)

    toggle.toggle()
    Thread.sleep(forTimeInterval: interval)
}
