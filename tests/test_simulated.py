import json
import runpy
import sys
import types
from pathlib import Path
import pytest

class UserError(Exception):
    pass
class Tree(dict):
    def __class_getitem__(cls, _):
        return cls
class Public:
    def write(self, fn): return fn
    def view(self, fn): return fn
class FakeGL:
    Contract = object
    public = Public()
    vm = types.SimpleNamespace(UserError=UserError, run_nondet_unsafe=lambda f, v: f())
    message = types.SimpleNamespace(sender_address="test-owner")
    eq_principle = types.SimpleNamespace(strict_eq=lambda f: f())
    nondet = types.SimpleNamespace(exec_prompt=None)

@pytest.fixture
def contract(monkeypatch):
    fake = FakeGL()
    m = types.ModuleType('genlayer')
    m.gl = fake
    m.TreeMap = Tree
    m.u256 = int
    monkeypatch.setitem(sys.modules, 'genlayer', m)
    ns = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'contracts/offer_scope.py'))
    c = ns['OfferScope']()
    c.records = Tree()
    return c, fake

HEADLINE='Free delivery on every order'
TERMS='Free delivery only applies to orders over fifty euros.'

def test_registration(contract):
    c, _ = contract
    assert c.get_count() == 0
    assert c.submit(HEADLINE, TERMS) == '0'
    assert c.submit(HEADLINE, TERMS) == '1'
    assert c.get_count() == 2
    assert json.loads(c.get_record('0'))['status'] == 'PENDING'

def test_invalid_inputs(contract):
    c, _ = contract
    for h,t in [('short', TERMS), (HEADLINE, 'short'), ('a'*501, TERMS), (HEADLINE,'a'*4001)]:
        with pytest.raises(UserError): c.submit(h,t)
    with pytest.raises(UserError): c.get_record('99')
    with pytest.raises(UserError): c.assess('99')
    assert c.get_count() == 0

@pytest.mark.parametrize(('support','condition','scope','expected'), [
    ('SUPPORTED','DISCLOSED','CONSISTENT','ALIGNED'),
    ('SUPPORTED','OMITTED','OVERBROAD','REVIEW_NEEDED'),
    ('UNCLEAR','UNCLEAR','UNCLEAR','INCONCLUSIVE'),
    ('CONTRADICTED','UNCLEAR','UNCLEAR','REVIEW_NEEDED'),
])
def test_outcomes(contract, support, condition, scope, expected):
    c, gl = contract
    c.submit(HEADLINE, TERMS)
    gl.nondet.exec_prompt = lambda *a, **k: {'claim_support':support,'material_condition':condition,'scope':scope,'terms_quote':'orders over fifty euros'}
    assert c.assess('0') == expected
    assert json.loads(c.get_record('0'))['status'] == expected
    with pytest.raises(UserError): c.assess('0')

@pytest.mark.parametrize('bad', [None, {}, {'claim_support':'SUPPORTED','material_condition':'DISCLOSED','scope':'WRONG'}, {'claim_support':'SUPPORTED','material_condition':'DISCLOSED','scope':'CONSISTENT','extra':'x'}])
def test_bad_response_no_state_write(contract, bad):
    c, gl = contract
    c.submit(HEADLINE, TERMS)
    gl.nondet.exec_prompt = lambda *a, **k: bad
    with pytest.raises(UserError): c.assess('0')
    assert json.loads(c.get_record('0'))['status'] == 'PENDING'
