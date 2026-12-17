import unittest
from unittest.mock import patch,MagicMock
from windows_lifecycle import attached_process

class LifecycleTests(unittest.TestCase):
    def test_attach_failure_cleanup(self):
        api=MagicMock()
        api.WaitForSingleObject.side_effect=[258,0]
        job=MagicMock()
        job.attach_handle.side_effect=RuntimeError("attach failed")
        with patch.dict("sys.modules",{"_winapi":api}):
            with self.assertRaisesRegex(RuntimeError,"attach failed"):
                with attached_process(job,11,12):
                    self.fail("Must not resume")
        api.TerminateProcess.assert_called_once_with(11,1)
        self.assertEqual([c.args for c in api.CloseHandle.call_args_list],[(12,),(11,)])
