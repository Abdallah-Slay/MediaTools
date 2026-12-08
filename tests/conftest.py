import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The app module imports tkinter / customtkinter at import time.
pytest.importorskip("tkinter")
pytest.importorskip("customtkinter")
pytest.importorskip("CTkMessagebox")


@pytest.fixture(scope="session")
def mt():
    import media_tools
    return media_tools
