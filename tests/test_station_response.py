import unittest
from station_keys import StationKeys
from station_response import response_mac,verify_response,encode_response
from station_protocol import sign,verify

class ResponseTests(unittest.TestCase):
    def test_binding(self):
        k=b"a"*32
        body=encode_response({"ok":True})
        sig=response_mac(k,"a",1,"claim",b"{}",body)
        self.assertTrue(verify_response(k,"a",1,"claim",b"{}",body,sig))
        for station,n,action,payload,result in (("b",1,"claim",b"{}",body),("a",2,"claim",b"{}",body),("a",1,"finish",b"{}",body),("a",1,"claim",b"x",body),("a",1,"claim",b"{}",b"x")):
            self.assertFalse(verify_response(k,station,n,action,payload,result,sig))
        self.assertFalse(verify(k,"a",1,"claim",b"{}",sig))
    def test_keys(self):
        keys=StationKeys()
        keys.configure("a",b"a"*32,authorized=True)
        with self.assertRaises(ValueError):
            keys.configure("b",b"a"*32,authorized=True)
        keys.configure("a",b"b"*32,authorized=True)
        self.assertEqual(keys.lookup("a"),b"b"*32)
        with self.assertRaises(ValueError):
            keys.revoke("a")
        keys.revoke("a",authorized=True)
        self.assertIsNone(keys.lookup("a"))
    def test_bounds(self):
        with self.assertRaises(ValueError):
            response_mac(b"a"*32,"a",1,"claim",b"",b"x"*65537)
