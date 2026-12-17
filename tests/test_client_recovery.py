import multiprocessing as mp
import os
import tempfile
import unittest
from pathlib import Path
from station_client import ClientSequence

def crash(path):
    seq=ClientSequence(path,"a")
    with seq.exclusive():
        os._exit(17)

class RecoveryTests(unittest.TestCase):
    def test_crash_and_recover(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/"client.db")
            seq=ClientSequence(path,"a")
            p=mp.get_context("spawn").Process(target=crash,args=(path,))
            p.start()
            try:
                p.join(15)
                self.assertEqual(p.exitcode,17)
                token=seq.ownership()
                self.assertIsNotNone(token)
                with self.assertRaises(RuntimeError):
                    with seq.exclusive():
                        self.fail("unexpected ownership")
                with self.assertRaises(ValueError):
                    seq.recover(token,authorized=True)
                seq.recover(token,authorized=True,worker_stopped=True)
                with seq.exclusive():
                    with self.assertRaises(RuntimeError):
                        seq.recover(token,authorized=True,worker_stopped=True)
                self.assertIsNone(seq.ownership())
            finally:
                if p.is_alive():
                    p.terminate()
                    p.join()
