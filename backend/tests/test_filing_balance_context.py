"""Mock Data. An annual row cannot substitute for a reporting instant."""
import pytest

from app.services.filing_balance_context import read_balances, validated_cash


XML = """<html xmlns="http://www.w3.org/1999/xhtml"
xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/instance"
xmlns:iso4217="http://www.xbrl.org/2003/iso4217" xmlns:us-gaap="http://fasb.org/us-gaap/2026">
<xbrli:context id="company"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">0000000123</xbrli:identifier></xbrli:entity>
<xbrli:period><xbrli:instant>2026-09-26</xbrli:instant></xbrli:period></xbrli:context>
<xbrli:unit id="u"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
<h2>Consolidated Balance Sheets</h2><table><tr><td>Cash and cash equivalents</td><td>
<ix:nonFraction name="us-gaap:CashAndCashEquivalentsAtCarryingValue" unitRef="u" id="f-1"
contextRef="company" scale="6" decimals="-6">123</ix:nonFraction></td></tr></table></html>"""


def test_explicit_undimensioned_instant():
    balances = read_balances(XML, "0000000123", "USD")
    item = validated_cash(balances, "2026-09-26", "USD", 123000000)
    assert item["fact_id"] == "f-1" and item["context_id"] == "company"
    assert item["amount"] == 123000000
    assert validated_cash(balances, "2026-09-26", "USD", 123000001) is None


@pytest.mark.parametrize("old,new", [
    ("0000000123","0000000999"), ("iso4217:USD","iso4217:EUR"), ("2026-09-26","2026-09-27"),
    ("</xbrli:entity>","<xbrli:segment/></xbrli:entity>"),
    ("<xbrli:period>","<xbrli:period><xbrli:startDate>2025-09-27</xbrli:startDate>"),
    ('contextRef="company"','contextRef="missing"'), ('scale="6"','scale="3"'),
    ("</xbrli:context>",'</xbrli:context><xbrli:context id="company"/>'),
    ("us-gaap/2026","wrong/2026"), ("<html","<!DOCTYPE html><html"),
])
def test_unsupported_or_inconsistent_context_cannot_release_a_hold(old,new):
    assert validated_cash(read_balances(XML.replace(old,new), "0000000123","USD"),
                          "2026-09-26", "USD", 123000000) is None
    assert not read_balances("", "0000000123", "USD")
