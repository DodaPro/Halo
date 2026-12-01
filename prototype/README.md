# Phase 0 Prototype — Alt Radial Drop Target

A minimal proof-of-concept for Halo's signature interaction. It does
**not** convert anything yet. It only proves three things on real
Windows:

1. A file drag in progress (from Explorer) can be detected system-wide.
2. Pressing the activation key during the drag shows a transparent,
   always-on-top radial circle at the cursor.
3. The circle is a real OLE drop target: dropping a file on a segment
   reports the file and the chosen target format.

The drop target always forces the **Copy** drop-effect, regardless of
held modifiers — originals can never be moved, deleted, or turned into
shortcuts by a Halo drop.

## Run

- Double-click `run_phase0.bat` (installs PySide6 if missing), or
- `pip install PySide6` then `python halo_radial_prototype.py`

## Test

1. Launch the prototype — a small control window opens.
2. Drag a file (PDF/PNG/MP4/MP3…) from Explorer.
3. While dragging, hold the activation key (default **ALT**; selectable
   in the control window: ALT / CTRL+ALT / SHIFT / CTRL).
4. The circle appears at the cursor; its segments switch to the dragged
   file's formats. Drop the file on a segment.
5. Success = the log shows `✔ WOULD CONVERT: <file> -> <FORMAT>`.

Also test: drag without the key (nothing should happen), ESC mid-drag
(circle disappears), drop outside the circle (circle disappears).

Everything is logged to `halo_phase0_log.txt` next to the script.
