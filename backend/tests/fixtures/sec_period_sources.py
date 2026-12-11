"""Mock Data filing sources for deterministic date and version tests."""
from datetime import date


def make_filing_sources(*, cik="0000000999", accession="0000000999-24-000001", form="10-Q",
                        filed="2024-08-12", end="2024-06-30", start="2024-01-01",
                        quarter_start="2024-04-01", fiscal_year=2024, fiscal_period="Q2", value=125):
    directory = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}"
    metadata = {"cik":cik,"form":form,"accession":accession,"filed":filed,"report_end":end,
        "filing_url":directory+"/mock.htm","index_url":directory+"/"+accession+"-index.htm",
        "submissions_url":"https://data.sec.gov/submissions/CIK"+cik+".json"}
    def context(ref,left):
        return (f'<xbrli:context id="{ref}"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">{cik}</xbrli:identifier>'
            f'</xbrli:entity><xbrli:period><xbrli:startDate>{left}</xbrli:startDate>'
            f'<xbrli:endDate>{end}</xbrli:endDate></xbrli:period></xbrli:context>')
    header={"DocumentType":form,"DocumentFiscalYearFocus":fiscal_year,"DocumentFiscalPeriodFocus":fiscal_period}
    cover = "".join(f'<ix:nonNumeric name="dei:{key}" contextRef="year">{v}</ix:nonNumeric>' for key,v in header.items())
    filing = ('<html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/instance" '
              'xmlns:dei="http://xbrl.sec.gov/dei/2024" xmlns:us-gaap="http://fasb.org/us-gaap/2024"><body>'
              +context("year",start)+context("quarter",quarter_start)+cover
              +'<ix:nonFraction name="us-gaap:NetIncomeLoss" contextRef="quarter">125</ix:nonFraction></body></html>')
    common={"end":end,"fy":fiscal_year,"fp":fiscal_period,"form":form,"filed":filed,"accn":accession}
    rows=[{**common,"start":start,"val":value*2},{**common,"start":quarter_start,"val":value}]
    payload={"cik":int(cik),"entityName":"Mock Data Company","facts":{"us-gaap":{
        "NetIncomeLoss":{"label":"Mock Data net income","units":{"USD": rows}},
        "CashAndCashEquivalentsAtCarryingValue":{"label":"Mock Data cash","units":{"USD":[{**common,"val":50}]}},
    }}}
    return metadata,filing,payload
