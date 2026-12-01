# -*- coding: utf-8 -*-
"""Halo — packaged entry point.

PyInstaller builds THIS file (see packaging/halo.spec); it simply
forwards to halo.app.main so the frozen app and the source checkout
share one code path.
"""

import sys

from halo.app import main

if __name__ == "__main__":
    sys.exit(main())
