"""Unittest discovery must not launch the standalone nginx integration fixture."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

class CameraFixtureImportTests(unittest.TestCase):
    def test_import_does_not_start_servers_or_require_generated_config(self):
        path=Path(__file__).with_name('test_cameras_serving.py')
        spec=importlib.util.spec_from_file_location('camera_serving_import_fixture',path)
        module=importlib.util.module_from_spec(spec)
        with patch('http.server.ThreadingHTTPServer',side_effect=AssertionError('server started on import')):
            spec.loader.exec_module(module)
        self.assertTrue(callable(module.main))
