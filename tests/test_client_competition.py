import multiprocessing as mp
import tempfile
import unittest
from pathlib import Path
from station_client import ClientSequence

def compete(path,start,release,results):
    seq=ClientSequence(path,"a")
    start.wait(10)
    try:
        with seq.exclusive():
            results.put("won")
            release.wait(15)
    except RuntimeError:
        results.put("blocked")

class ClientCompetition(unittest.TestCase):
    def test_two_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/"client.db")
            ClientSequence(path,"a")
            ctx=mp.get_context("spawn")
            start,release=ctx.Event(),ctx.Event()
            results=ctx.Queue()
            ps=[ctx.Process(target=compete,args=(path,start,release,results)) for _ in range(2)]
            try:
                for proc in ps: proc.start()
                start.set()
                self.assertEqual(sorted(results.get(timeout=15) for _ in ps),["blocked","won"])
            finally:
                release.set()
                for proc in ps:
                    if proc.pid is not None:
                        proc.join(5)
                        if proc.is_alive():
                            proc.terminate()
                            proc.join()
                results.close()
                results.join_thread()
            self.assertTrue(all(proc.exitcode==0 for proc in ps))
            self.assertIsNone(ClientSequence(path,"a").ownership())
