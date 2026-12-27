import os
from unittest import mock

from cryptography import x509
from cryptography.x509.oid import NameOID

from mitmproxy.test import taddons
from mitmproxy.utils import magisk


def test_get_ca(tdata):
    with taddons.context() as tctx:
        tctx.options.confdir = tdata.path("mitmproxy/data/confdir")
        ca = magisk.get_ca_from_files()
        assert isinstance(ca, x509.Certificate)


def test_subject_hash_old(tdata):
    # checks if the hash is the same as that coming from openssl
    with taddons.context() as tctx:
        tctx.options.confdir = tdata.path("mitmproxy/data/confdir")
        ca = magisk.get_ca_from_files()
        our_hash = magisk.subject_hash_old(ca)
        assert our_hash == "efb15d7d"


def test_subject_hash_old_leading_zero():
    # openssl pads the hash to 8 digits, and Android looks up the file by that name.
    ca = mock.Mock()
    ca.subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test6")])
    assert magisk.subject_hash_old(ca) == "03e1405e"


def test_magisk_write(tdata, tmp_path):
    # checks if the hash is the same as that coming from openssl
    with taddons.context() as tctx:
        tctx.options.confdir = tdata.path("mitmproxy/data/confdir")
        magisk_path = tmp_path / "mitmproxy-magisk-module.zip"
        magisk.write_magisk_module(magisk_path)

        assert os.path.exists(magisk_path)
