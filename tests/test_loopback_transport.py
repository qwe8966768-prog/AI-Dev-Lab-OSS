import unittest
from unittest.mock import patch,MagicMock
from loopback_transport import LoopbackTransport
from local_provider import register_local
from provider_registry import ProviderRegistry

class TransportTests(unittest.TestCase):
    def test_endpoint(self):
        for host in ("localhost","192.168.1.1","example.com","127.0.0.2"):
            with self.assertRaises(ValueError):
                LoopbackTransport(11434,host=host)
    @patch("loopback_transport.http.client.HTTPConnection")
    def test_send(self,cls):
        conn=cls.return_value
        response=conn.getresponse.return_value
        response.status=200
        response.getheader.return_value="identity"
        response.read.return_value=b"{}"
        self.assertEqual(LoopbackTransport(11434).send(b"{}",timeout=5),(200,b"{}"))
        cls.assert_called_once_with("127.0.0.1",11434,timeout=5)
        self.assertEqual(conn.request.call_args.args[:2],("POST","/v1/chat/completions"))
        conn.close.assert_called_once()
    @patch("loopback_transport.http.client.HTTPConnection")
    def test_redirect_not_followed(self,cls):
        conn=cls.return_value
        response=conn.getresponse.return_value
        response.status=302
        response.getheader.return_value="identity"
        response.read.return_value=b""
        self.assertEqual(LoopbackTransport(11434).send(b"{}",timeout=5)[0],302)
        self.assertEqual(conn.request.call_count,1)
    @patch("loopback_transport.http.client.HTTPConnection")
    def test_oversize(self,cls):
        conn=cls.return_value
        response=conn.getresponse.return_value
        response.getheader.return_value="identity"
        response.read.return_value=b"x"*(2*1024*1024+1)
        with self.assertRaises(ValueError):
            LoopbackTransport(11434).send(b"{}",timeout=5)
        conn.close.assert_called_once()
    @patch("loopback_transport.http.client.HTTPConnection")
    def test_probe_failure(self,cls):
        cls.return_value.request.side_effect=TimeoutError()
        self.assertFalse(LoopbackTransport(11434).probe())
        cls.return_value.close.assert_called_once()
    def test_disabled_registration(self):
        reg=ProviderRegistry()
        register_local(reg,"local","model",11434)
        self.assertEqual(reg.candidates(),())
