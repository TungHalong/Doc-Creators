"""V0.7: case-scoped multi-document review; proposals are not legal conclusions."""
from core import clean, digest, hash_bytes, norm, check_matrix
from reasoning import candidate_kinds, PRODUCTS
import re

RELATIONS = {'references', 'amends', 'replaces', 'cancels'}
NON_ACTION = {'reference_only', 'outside_scope', 'cancelled', 'condition_not_met'}


def flags(text):
    n = norm(text)
    patterns = {
        'conditional': r'\b(neu|chi khi|truong hop|voi dieu kien)\b',
        'negated': r'\b(khong yeu cau|khong can|khong phai|mien|chi de biet)\b',
        'change': r'\b(huy bo|bai bo|thay the|sua doi|bo sung|dieu chinh)\b',
        'indirect': r'\b(gui ban tong ket|mong nhan y kien|phan hoi bang van ban|gui ket qua)\b',
    }
    return [k for k, pattern in patterns.items() if re.search(pattern, n)]


def prepare_review(ws, case, as_of):
    snap = ws.get('case', case)
    if ws.regenerate_check(case):
        raise ValueError('Nguon ho so da thay doi; cap nhat snapshot')
    sources, anchors, groups = [], {}, {}
    for pin in sorted(snap['sources'], key=lambda r: r['id']):
        s = ws.get('source', pin['id'])
        if any(s[k] != pin[k] for k in ('version', 'digest')):
            raise ValueError('Phien ban nguon khong khop')
        p = (ws.root / s['object']).resolve()
        if not p.is_relative_to(ws.root) or not p.is_file() or hash_bytes(p.read_bytes()) != s['sha256']:
            raise ValueError('Ban goc nguon khong khop')
        if not ws.source_ok(s, as_of):
            raise ValueError('Nguon chua co hieu luc: ' + s['id'])
        sources.append({**pin, 'role': s['role'], 'number': s['document_number']})
        for seg in s['segments']:
            ref = {'id': s['id'], 'version': s['version'], 'locator': seg['locator'], 'quote': seg['text']}
            aid = 'A' + digest(ref)[:20]
            if aid in anchors:
                raise ValueError('Trung neo nguon')
            kinds = candidate_kinds(seg['text']) if s['role'] == 'incoming' else []
            f = flags(seg['text']) if s['role'] == 'incoming' else []
            if 'indirect' in f and not kinds:
                n = norm(seg['text'])
                kinds = ['comment'] if 'mong nhan y kien' in n else ['reply'] if 'phan hoi bang van ban' in n else ['report']
            anchors[aid] = {'ref': ref, 'role': s['role'], 'flags': f, 'suggested': kinds}
            if s['role'] == 'facts':
                m = re.fullmatch(r'([^:\n]{1,100}):\s*(\S.*)', seg['text'])
                if m:
                    label, value = m.groups()
                    key = norm(label)
                    if key:
                        groups.setdefault(key, []).append({'anchor': aid, 'label': label.strip(), 'value': value.strip()})
    if not any(a['role'] == 'incoming' for a in anchors.values()):
        raise ValueError('Can van ban den trong snapshot')
    conflicts = {k: v for k, v in groups.items() if len({x['value'] for x in v}) > 1}
    p = {'case': case, 'case_version': snap['version'], 'as_of': as_of, 'sources': sources, 'anchors': anchors,
         'conflicts': conflicts, 'status': 'proposal_only'}
    return {**p, 'digest': digest(p)}


def fresh(ws, proposal):
    current = prepare_review(ws, proposal['case'], proposal['as_of'])
    if current != proposal:
        raise ValueError('De xuat/nguon da thay doi; phan tich lai')
    return current


def empty_review(proposal):
    return {'relations': [], 'decisions': {k: {'status': 'unresolved', 'reason': '', 'kinds': [], 'condition_evidence': []}
            for k, a in proposal['anchors'].items() if a['role'] == 'incoming'}, 'resolutions': {}}


def inspect_review(ws, proposal, config):
    fresh(ws, proposal)
    if not isinstance(config, dict) or set(config) != {'relations', 'decisions', 'resolutions'}:
        raise ValueError('Can relations, decisions, resolutions')
    anchors = proposal['anchors']
    incoming = {k for k, a in anchors.items() if a['role'] == 'incoming'}
    decisions, relations, resolutions = (config[k] for k in ('decisions', 'relations', 'resolutions'))
    if not isinstance(decisions, dict) or set(decisions) != incoming:
        raise ValueError('Phai doi chieu tung doan van ban den')
    if not isinstance(relations, list) or not isinstance(resolutions, dict) or set(resolutions) - set(proposal['conflicts']):
        raise ValueError('Quan he hoac giai quyet mau thuan khong hop le')
    blockers, edges, canceled = [], {}, set()
    for r in relations:
        if not isinstance(r, dict) or set(r) != {'old', 'new', 'kind', 'reason'}:
            raise ValueError('Quan he can old, new, kind, reason')
        old, new = r['old'], r['new']
        if old not in incoming or new not in incoming or anchors[old]['ref']['id'] == anchors[new]['ref']['id'] or r['kind'] not in RELATIONS or not clean(r['reason']):
            raise ValueError('Quan he phai co hai doan thuoc hai van ban den va ly do')
        if r['kind'] != 'references':
            edges.setdefault(old, set()).add(new)
        if r['kind'] in ('cancels', 'replaces'):
            canceled.add(old)
    visiting, visited = set(), set()
    def visit(k):
        if k in visiting:
            raise ValueError('Quan he thay doi tao chu trinh')
        if k in visited:
            return
        visiting.add(k)
        for n in edges.get(k, ()):
            visit(n)
        visiting.remove(k)
        visited.add(k)
    for k in edges:
        visit(k)
    excluded = set()
    for key, candidates in proposal['conflicts'].items():
        r = resolutions.get(key, {})
        ids = {x['anchor'] for x in candidates}
        if not isinstance(r, dict) or set(r) != {'anchor', 'reason'} or r.get('anchor') not in ids or not clean(r.get('reason')):
            blockers.append('Mau thuan chua giai quyet: ' + key)
            excluded.update(ids)
        else:
            excluded.update(ids - {r['anchor']})
    rows, products = [], {}
    for aid in sorted(incoming):
        d = decisions[aid]
        if not isinstance(d, dict) or set(d) != {'status', 'reason', 'kinds', 'condition_evidence'}:
            raise ValueError('Dong doi chieu sai cau truc')
        status, kinds, ev = d['status'], d['kinds'], d['condition_evidence']
        if status not in NON_ACTION | {'action', 'unresolved', 'conditional_pending'} or not isinstance(kinds, list) or not all(isinstance(k, str) and k in PRODUCTS for k in kinds) or not isinstance(ev, list) or not all(isinstance(k, str) and k in anchors and k != aid and anchors[k]['role'] == 'facts' for k in ev):
            raise ValueError('Trang thai, loai van ban hoac can cu dieu kien sai')
        if status in ('unresolved', 'conditional_pending') or not clean(d['reason']):
            blockers.append(aid + ': chua lam ro')
        if aid in canceled and status != 'cancelled':
            blockers.append(aid + ': can doi chieu quan he huy/thay the')
        if status == 'cancelled' and aid not in canceled:
            blockers.append(aid + ': thieu doan huy/thay the')
        if status == 'condition_not_met' or (status == 'action' and 'conditional' in anchors[aid]['flags']):
            if not ev:
                blockers.append(aid + ': thieu du lieu xac nhan dieu kien')
        if excluded.intersection(ev):
            blockers.append(aid + ': du lieu dieu kien mau thuan/da loai')
        if status != 'action' and kinds:
            blockers.append(aid + ': loai san pham chi ap dung cho action')
        if status == 'action':
            if not kinds:
                blockers.append(aid + ': chua chon loai van ban')
            ref = anchors[aid]['ref']
            task = 'T' + digest(ref)[:20]
            rows.append({'task_id': task, 'requirement': ref['quote'], 'source': ref, 'answer': '', 'evidence': [], 'status': 'pending', 'reviewer': ''})
            for k in sorted(set(kinds)):
                products.setdefault(k, []).append(task)
    return {'ready': not blockers, 'blockers': blockers, 'rows': rows, 'products': products,
            'excluded_anchors': sorted(excluded | canceled), 'status': 'review_candidate', 'warning': 'Chi kiem tra cau truc va dau vet; can doi chieu noi dung, tham quyen, dieu kien va mau thuan.'}


def save_review(ws, proposal, config, reviewer, *, confirmed=False):
    if not confirmed or not clean(reviewer):
        raise ValueError('Can nguoi xac nhan da doc day du nguon')
    report = inspect_review(ws, proposal, config)
    if not report['ready']:
        raise ValueError('; '.join(report['blockers']))
    return ws.put('plan', proposal['case'] + '-multi-v07', {'proposal': proposal, 'config': config, 'report': report, 'status': 'reviewed_not_issued'}, reviewer)


def check_reviewed_matrix(ws, case, as_of, rows):
    saved = ws.get('plan', case + '-multi-v07')
    p = saved['proposal']
    if saved['status'] != 'reviewed_not_issued' or p['case'] != case or p['as_of'] != as_of:
        raise ValueError('Ho so/ ngay doi chieu khong khop')
    result = inspect_review(ws, p, saved['config'])
    expected = {r['task_id']: (r['requirement'], r['source']) for r in result['rows']}
    actual = {r['task_id']: (r['requirement'], r['source']) for r in rows}
    if not result['ready'] or len(actual) != len(rows) or actual != expected:
        raise ValueError('Ma tran thieu, thua hoac sua yeu cau da doi chieu')
    allowed = {s['id'] for s in p['sources']}
    if any(e['id'] not in allowed for r in rows for e in r.get('evidence', [])):
        raise ValueError('Can cu nam ngoai snapshot ho so')
    excluded_refs = [p['anchors'][k]['ref'] for k in result['excluded_anchors']]
    if any(e['id'] == x['id'] and e['version'] == x['version'] and e['locator'] == x['locator']
           for r in rows for e in r.get('evidence', []) for x in excluded_refs):
        raise ValueError('Can cu da bi loai trong doi chieu da duyet')
    return check_matrix(rows, ws, as_of)


def product_rows(ws, case, as_of, rows, kind):
    errors = check_reviewed_matrix(ws, case, as_of, rows)
    if errors:
        raise ValueError('; '.join(errors))
    products = ws.get('plan', case + '-multi-v07')['report']['products']
    ids = set(products.get(kind, []))
    if not ids:
        raise ValueError('Loai van ban khong nam trong danh muc da doi chieu')
    return [r for r in rows if r['task_id'] in ids]
