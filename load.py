"""Load the DDEX DSR-2655 sample into SQLite and run checks.sql.
Usage: py load.py "<folder containing the DDEX sample files>"
Licensor 2's claim is read from the overview workbook, because the
supplied 2b .txt file is a byte-for-byte copy of Licensor 1's 2a file."""
import glob, os, sqlite3, sys, zipfile
import xml.etree.ElementTree as ET

src = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'

def tsv(prefix):
    path = glob.glob(os.path.join(glob.escape(src), prefix + '*.txt'))[0]
    with open(path, encoding='latin-1') as f:
        return [[c.strip() for c in l.rstrip('\r\n').split('\t')] for l in f if l.strip()]

def sheet(name_part):
    z = zipfile.ZipFile(glob.glob(os.path.join(glob.escape(src), '*.xlsx'))[0])
    strings = [''.join(t.text or '' for t in si.iter(NS + 't'))
               for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    names = [s.get('name') for s in ET.fromstring(z.read('xl/workbook.xml')).iter(NS + 'sheet')]
    i = next(k for k, n in enumerate(names, 1) if name_part in n)
    out = []
    for r in ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml')).iter(NS + 'row'):
        row = []
        for c in r:
            col = 0
            for ch in c.get('r'):
                if ch.isalpha(): col = col * 26 + ord(ch) - 64
            v = c.find(NS + 'v')
            row += [''] * (col - len(row))
            if v is not None:
                row[col - 1] = strings[int(v.text)].strip() if c.get('t') == 's' else v.text
        out.append(row)
    return out

def records(rows, tag):
    """Rows of one record type as dicts keyed by that type's # header line."""
    head = next(r for r in rows if r and r[0] == '#' + tag)
    return [dict(zip(head[1:], r[1:] + [''] * len(head)))
            for r in rows if r and r[0] == tag]

db = sqlite3.connect(':memory:')
db.create_function('norm', 1, lambda s: (s or '').strip().upper())
num = lambda s: float(s) if s not in ('', None) else None

dsr = tsv('1 -')
db.execute('create table dsr_usage(resource_id, isrc, title, sales_tx, usages real)')
assets = {a['DspResourceId']: a for a in records(dsr, 'AS02.03')}
for s in records(dsr, 'SU02.02'):
    a = assets[s['TransactedResource']]
    db.execute('insert into dsr_usage values(?,?,?,?,?)', (a['DspResourceId'], a['ResourceISRC'],
               a['ResourceTitle'], s['SalesTransactionId'], num(s['NumberOfStreams'])))
db.execute('create table dsr_summary(total_usages real, net_revenue real)')
for s in records(dsr, 'SY01.02'):
    db.execute('insert into dsr_summary values(?,?)', (num(s['TotalUsages']), num(s['NetRevenue'])))

db.execute('''create table claims(licensor, claim_id int, resource_id, isrc, title, work_id, iswc,
  share real, sales_tx, usages real, rev_gbp real, rev_eur real, tariff_pct real, amount real, fx real)''')
db.execute('create table claim_header(licensor, controller_name, fx real, total real)')
for lic, rows in (('Licensor1', tsv('2a')), ('Licensor2', sheet('(2b)'))):
    h = records(rows, 'CS01')[0]
    db.execute('insert into claim_header values(?,?,?,?)', (lic, h['RightsControllerName'],
               num(h['ExchangeRate']), num(h['TotalClaimedAmount'])))
    for c in records(rows, 'CD01'):
        db.execute('insert into claims values(' + ','.join('?' * 15) + ')', (lic, int(c['ClaimID']),
            c['DspResourceId'], c['ISRC'], c['ResourceTitle'], c['LicensorWorkId'], c['ISWC'],
            num(c['BlendedShareClaimedForMechAndPerf']), c['SalesTransactionId'], num(c['Usages']),
            num(c['GeneratedRevenueExcSalesTaxInCurrencyOfReporting']),
            num(c['GeneratedRevenueExcSalesTaxInCurrencyOfInvoicing']),
            num(c['TariffParameterValue']), num(c['ClaimedAmount']), num(h['ExchangeRate'])))

db.execute('''create table corrections(claim_id int, resource_id, title, work_id, share_new real,
  sales_tx, usages real, rev_eur real, tariff_type_new, amount_old real, amount_new real, delta real, fx real)''')
ccm = tsv('4 -'); h = records(ccm, 'CS01')[0]
for c in records(ccm, 'CD02'):
    c = {k.strip(): v for k, v in c.items()}
    db.execute('insert into corrections values(' + ','.join('?' * 13) + ')', (int(c['CorrectedClaimId']),
        c['DspResourceId'], c['ResourceTitle'], c['LicensorWorkId'],
        num(c['BlendedShareClaimedForMechAndPerfCorrected']), c['SalesTransactionId'], num(c['Usages']),
        num(c['GeneratedRevenueExcSalesTaxInCurrencyOfInvoicing']), c['TariffParameterTypeCorrected'],
        num(c['ClaimedAmountOriginal']), num(c['ClaimedAmountCorrected']), num(c['ClaimedAmountDelta']),
        num(next(v for k, v in h.items() if k.strip() == 'ExchangeRate'))))

# The rate the DSP says it expected (record discrepancy Disc101)
exp = next(d for d in records(tsv('3a'), 'CDD1') if d['DiscrepantCellName'] == 'ExchangeRate')
db.execute('create table params(expected_fx real)')
db.execute('insert into params values(?)', (num(exp['ValueExpected']),))

sql = open(os.path.join(here, 'checks.sql'), encoding='utf8').read()
for block in sql.split('-- CHECK ')[1:]:
    title, body = block.split('\n', 1)
    cur = db.execute(body)
    print('\n== ' + title)
    print(' | '.join(d[0] for d in cur.description))
    for r in cur: print(' | '.join('' if v is None else str(v) for v in r))
