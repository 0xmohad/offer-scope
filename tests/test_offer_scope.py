import json
import pytest

CONTRACT = 'contracts/offer_scope.py'
HEADLINE = 'Free delivery on every order'
TERMS = 'Free delivery only applies to orders over fifty euros.'


def test_submit_and_read(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    assert c.get_count() == 0
    assert c.submit(HEADLINE, TERMS) == '0'
    assert c.get_count() == 1
    r = json.loads(c.get_record('0'))
    assert r['status'] == 'PENDING' and r['headline'] == HEADLINE
    assert c.submit('Save twenty percent today', 'The twenty percent reduction is only valid today.') == '1'


def test_invalid_and_unknown(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    with direct_vm.expect_revert('Headline must contain'):
        c.submit('short', TERMS)
    with direct_vm.expect_revert('Terms must contain'):
        c.submit(HEADLINE, 'short')
    with direct_vm.expect_revert('Unknown record'):
        c.get_record('44')
    with direct_vm.expect_revert('Unknown record'):
        c.assess('44')
    assert c.get_count() == 0


@pytest.mark.parametrize(('response', 'expected'), [
    ({'claim_support': 'SUPPORTED', 'material_condition': 'DISCLOSED', 'scope': 'CONSISTENT'}, 'ALIGNED'),
    ({'claim_support': 'SUPPORTED', 'material_condition': 'OMITTED', 'scope': 'OVERBROAD'}, 'REVIEW_NEEDED'),
    ({'claim_support': 'UNCLEAR', 'material_condition': 'UNCLEAR', 'scope': 'UNCLEAR'}, 'INCONCLUSIVE'),
    ({'claim_support': 'CONTRADICTED', 'material_condition': 'UNCLEAR', 'scope': 'UNCLEAR'}, 'REVIEW_NEEDED'),
])
def test_decisions(direct_vm, direct_deploy, response, expected):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    c.submit(HEADLINE, TERMS)
    response['terms_quote'] = 'orders over fifty euros'
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(response))
    assert c.assess('0') == expected
    assert json.loads(c.get_record('0'))['status'] == expected
    with direct_vm.expect_revert('Record already assessed'):
        c.assess('0')


def test_revise_and_validator(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    c.submit(HEADLINE, TERMS)
    with direct_vm.expect_revert('Assess this record'):
        c.revise('0', 'Delivery on orders over fifty euros')
    response = {'claim_support':'SUPPORTED', 'material_condition':'OMITTED', 'scope':'OVERBROAD', 'terms_quote':'orders over fifty euros'}
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(response))
    assert c.assess('0') == 'REVIEW_NEEDED'
    assert direct_vm.run_validator() is True
    revised = c.revise('0', 'Free delivery on orders over fifty euros')
    assert revised == '1'
    assert json.loads(c.get_record('1'))['parent'] == '0'
    assert json.loads(c.get_record('0'))['child'] == '1'
    with direct_vm.expect_revert('already revised'):
        c.revise('0', 'A second revised public headline')

def test_bad_quote(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    c.submit(HEADLINE, TERMS)
    response = {'claim_support':'SUPPORTED', 'material_condition':'DISCLOSED', 'scope':'CONSISTENT', 'terms_quote':'invented phrase'}
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(response))
    with direct_vm.expect_revert('Invalid or ungrounded'):
        c.assess('0')
    assert json.loads(c.get_record('0'))['status'] == 'PENDING'


def test_validator_rejects_material_disagreement(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    c.submit(HEADLINE, TERMS)
    lead = {'claim_support':'SUPPORTED', 'material_condition':'OMITTED', 'scope':'OVERBROAD', 'terms_quote':'orders over fifty euros'}
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(lead))
    c.assess('0')
    assert direct_vm.run_validator() is True
    direct_vm.clear_mocks()
    changed = dict(lead, scope='CONSISTENT')
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(changed))
    assert direct_vm.run_validator() is False
    assert direct_vm.run_validator(leader_result=json.dumps(dict(lead, terms_quote='invented phrase'))) is False
    assert direct_vm.run_validator(leader_error=Exception('failed')) is False

def test_only_owner_can_revise(direct_vm, direct_deploy):
    c = direct_deploy(CONTRACT, sdk_version="v0.2.16")
    from genlayer import Address
    c.submit(HEADLINE, TERMS)
    response = {'claim_support':'UNCLEAR', 'material_condition':'UNCLEAR', 'scope':'UNCLEAR', 'terms_quote':'orders over fifty euros'}
    direct_vm.mock_llm(r'.*Compare a public offer headline.*', json.dumps(response))
    with direct_vm.prank(Address('0x' + 'b'*40)):
        with direct_vm.expect_revert('Only the submitter can assess'):
            c.assess('0')
    c.assess('0')
    with direct_vm.prank(Address('0x' + 'b'*40)):
        with direct_vm.expect_revert('Only the submitter'):
            c.revise('0', 'A changed headline for this offer')
    assert c.get_count() == 1
