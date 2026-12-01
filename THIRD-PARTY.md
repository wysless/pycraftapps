# Third-Party Software Notices

**PyCraftApps** itself is licensed under the **Apache License, Version 2.0** (see `LICENSE`).
The following third-party libraries are used by the applications and/or bundled into standalone executables (Windows `.exe` and Linux binaries):

| Library | Purpose | License | Repository / Homepage |
| :--- | :--- | :--- | :--- |
| **CustomTkinter** (`>=5.2.2`) | Modern Tkinter UI widgets & theming | [MIT License](licenses/CUSTOMTKINTER-LICENSE.txt) | https://github.com/TomSchimansky/CustomTkinter |
| **Pillow** (`>=10.0.0`) | Image, thumbnail, and `.ico` processing | [HPND License](licenses/PILLOW-LICENSE.txt) (MIT-CMU style) | https://python-pillow.org |
| **pystray** (`>=0.19.5`) | System tray icon & notifications (`AutoShutdown`) | [LGPL-3.0-or-later](licenses/PYSTRAY-COPYING.LGPL.txt) ([GPL-3.0](licenses/PYSTRAY-COPYING.txt)) | https://github.com/moses-palmer/pystray |

---

## Notice Regarding `pystray` (LGPL-3.0) in Standalone Executables

- In the source repository, `pystray` is imported solely as an unmodified external dependency.
- When `AutoShutdown` is packaged into a standalone single-file executable (`dist/windows/AutoShutdown.exe` on Windows or `dist/linux/AutoShutdown` on Linux) via PyInstaller (`--onefile`), `pystray` is bundled inside the archive.
- In accordance with **Section 4 of the GNU Lesser General Public License v3.0 (LGPL-3.0)**:
  1. The complete source code of `PyCraftApps` and the build scripts (`build/build_one.py`, `build/build_all.py`) are provided in this repository so any user can modify or replace the `pystray` library and rebuild the executable (`python build/build_one.py autoshutdown`).
  2. The full license texts are included in this repository and bundled into the standalone packages under [`licenses/`](licenses/) ([`PYSTRAY-COPYING.LGPL.txt`](licenses/PYSTRAY-COPYING.LGPL.txt) and [`PYSTRAY-COPYING.txt`](licenses/PYSTRAY-COPYING.txt)), and are also available at https://www.gnu.org/licenses/lgpl-3.0.html and in the `pystray` package distribution (`pip show pystray`).
