# PointerFlow Brand Guide

PointerFlow is the working brand for this project. It is an internal product
direction, not a trademark-vetted name.

## Positioning

PointerFlow is a macOS cursor motion lab for generating, inspecting, and
replaying natural pointer paths before any real cursor event is posted.

The project should feel like an engineering tool: precise, inspectable, calm,
and limited to reviewed pointer-path work.

## Tagline

Natural cursor motion, visible before it moves.

## Audience

PointerFlow is for developers and QA engineers who need cursor movement that can
be tuned, tested, plotted, and audited without depending on live macOS events.

## Core Promise

PointerFlow turns raw cursor jumps into smooth, configurable pointer paths that
can be reviewed before they control the real pointer.

## Voice

- Clear over clever.
- Concrete over hype.
- Safety-first when discussing real cursor movement.
- Use inspection language for dry runs, plots, fixtures, and reports.

## Preferred Terms

- Use `natural cursor motion` instead of `human-like mouse movement` in public
  marketing copy.
- Use `path samples`, `motion profiles`, and `inspection reports` when talking
  about generated output.
- Use `replay` when describing real cursor movement from generated samples.
- Use `pointerflow` in new command examples.
- Mention `human_mouse.py` only as the V1 compatibility shim for older scripts.

## Avoid

- Claims about hidden operation, platform-rule workarounds, or unsupported
  automation behavior.
- Overpromising realism.
- Copy that makes the tool sound random or uncontrolled.

## Visual Direction

The visual language should put the path first. Reports should use restrained
colors, high contrast, and clear start/end markers:

- Ink: `#18222f`
- Blueprint: `#315c9b`
- Teal start marker: `#1f8a5b`
- Copper end marker: `#c75c34`
- Paper canvas: `#f7f4ed`

## Current Brand Surfaces

- `README.md` introduces the project and should use the PointerFlow name first.
- `pointerflow --help` is the primary command-line brand surface.
- `docs/v1.md` defines the supported V1 behavior and non-goals.
- SVG plot reports should carry a small PointerFlow label.
