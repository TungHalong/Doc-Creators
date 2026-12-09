import copy
import tempfile
import unittest
from pathlib import Path
from core import Workspace, confirm_row
from multi_review import prepare_review, empty_review, inspect_review, save_review, check_reviewed_matrix

DATE = '2026-12-09'


class MultiReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.ws = Workspace(self.root / 'ws')
        self.case, _ = self.ws.create_case('Synthetic case', 'reviewer')
        self.add('A', 'Yêu cầu báo cáo kết quả.\nNếu đủ dữ liệu, lập kế hoạch.\nChỉ để biết.', 'incoming')
        self.add('B', 'Hủy bỏ yêu cầu báo cáo tại văn bản trước.\nMong nhận ý kiến chính thức.', 'incoming')
        self.add('F', 'Số phiếu: 10\nĐiều kiện: Đủ dữ liệu', 'facts')
        self.add('G', 'Số phiếu: 12', 'facts')
        self.add('X', 'Số phiếu: 999', 'facts')
        self.ws.snapshot(self.case, ['A', 'B', 'F', 'G'], 'reviewer')
        self.p = prepare_review(self.ws, self.case, DATE)
        self.c = empty_review(self.p)

    def tearDown(self):
        self.ws.close()
        self.tmp.cleanup()

    def add(self, id, text, role):
        path = self.root / (id + '.txt')
        path.write_text(text, encoding='utf-8')
        return self.ws.import_source(path, id, 'reviewer', approved=True, role=role)

    def anchor(self, id, locator):
        return next(k for k, a in self.p['anchors'].items() if a['ref']['id'] == id and a['ref']['locator'] == locator)

    def decide(self, id, locator, status, kinds=(), evidence=()):
        self.c['decisions'][self.anchor(id, locator)] = {'status': status, 'reason': 'Synthetic reviewed reason', 'kinds': list(kinds), 'condition_evidence': list(evidence)}

    def relation(self, kind='cancels'):
        return {'old': self.anchor('A', 'L1'), 'new': self.anchor('B', 'L1'), 'kind': kind, 'reason': 'Reviewed relation'}

    def complete(self):
        self.c['relations'] = [self.relation()]
        self.decide('A', 'L1', 'cancelled')
        self.decide('A', 'L2', 'action', ['plan'], [self.anchor('F', 'L2')])
        self.decide('A', 'L3', 'reference_only')
        self.decide('B', 'L1', 'reference_only')
        self.decide('B', 'L2', 'action', ['comment'])
        self.c['resolutions'] = {k: {'anchor': self.anchor('F', 'L1'), 'reason': 'Checked synthetic original'} for k in self.p['conflicts']}
        return self.c

    def inspect(self):
        return inspect_review(self.ws, self.p, self.c)

    def save(self):
        self.complete()
        save_review(self.ws, self.p, self.c, 'reviewer', confirmed=True)
        return self.inspect()['rows']

    def test_sources_case_only(self):
        self.assertEqual({s['id'] for s in self.p['sources']}, {'A', 'B', 'F', 'G'})

    def test_explicit_reference_only(self):
        self.add('R', 'Reference not selected', 'reference')
        self.assertEqual(prepare_review(self.ws, self.case, DATE), self.p)

    def test_conditional_flag(self):
        self.assertIn('conditional', self.p['anchors'][self.anchor('A', 'L2')]['flags'])

    def test_negation_flag(self):
        self.assertIn('negated', self.p['anchors'][self.anchor('A', 'L3')]['flags'])

    def test_change_flag(self):
        self.assertIn('change', self.p['anchors'][self.anchor('B', 'L1')]['flags'])

    def test_indirect_flag(self):
        a = self.p['anchors'][self.anchor('B', 'L2')]
        self.assertIn('indirect', a['flags'])
        self.assertIn('comment', a['suggested'])

    def test_conflict(self):
        self.assertEqual(len(self.p['conflicts']), 1)
        self.assertEqual({x['value'] for v in self.p['conflicts'].values() for x in v}, {'10', '12'})

    def test_pending_blocks(self):
        self.assertFalse(self.inspect()['ready'])

    def test_missing_segment(self):
        self.complete()
        del self.c['decisions'][self.anchor('A', 'L3')]
        with self.assertRaises(ValueError): self.inspect()

    def test_full_review(self):
        self.complete()
        r = self.inspect()
        self.assertTrue(r['ready'], r['blockers'])
        self.assertEqual(set(r['products']), {'plan', 'comment'})
        self.assertEqual(len(r['rows']), 2)
        self.assertTrue(all(x['status'] == 'pending' for x in r['rows']))

    def test_cancel_without_relation(self):
        self.complete()
        self.c['relations'] = []
        self.assertFalse(self.inspect()['ready'])

    def test_reference_not_cancel(self):
        self.complete()
        self.c['relations'] = [self.relation('references')]
        self.assertFalse(self.inspect()['ready'])

    def test_same_source_relation(self):
        self.complete()
        self.c['relations'][0]['new'] = self.anchor('A', 'L2')
        with self.assertRaises(ValueError): self.inspect()

    def test_relation_cycle(self):
        self.complete()
        r = self.relation('amends')
        self.c['relations'].append({**r, 'old': r['new'], 'new': r['old']})
        with self.assertRaises(ValueError): self.inspect()

    def test_condition_without_evidence(self):
        self.complete()
        self.decide('A', 'L2', 'action', ['plan'])
        self.assertFalse(self.inspect()['ready'])

    def test_condition_pending(self):
        self.complete()
        self.decide('A', 'L2', 'conditional_pending')
        self.assertFalse(self.inspect()['ready'])

    def test_condition_not_met(self):
        self.complete()
        self.decide('A', 'L2', 'condition_not_met', evidence=[self.anchor('F', 'L2')])
        self.assertTrue(self.inspect()['ready'])

    def test_conflict_pending(self):
        self.complete()
        self.c['resolutions'] = {}
        self.assertFalse(self.inspect()['ready'])

    def test_conflict_invalid_choice(self):
        self.complete()
        self.c['resolutions'][next(iter(self.p['conflicts']))]['anchor'] = self.anchor('F', 'L2')
        self.assertFalse(self.inspect()['ready'])

    def test_conflicting_condition_evidence(self):
        self.complete()
        self.decide('A', 'L2', 'action', ['plan'], [self.anchor('G', 'L1')])
        self.assertFalse(self.inspect()['ready'])

    def test_stale_source(self):
        self.complete()
        self.add('F', 'Số phiếu: 15', 'facts')
        with self.assertRaises(ValueError): self.inspect()

    def test_tampered_proposal(self):
        self.complete()
        self.p['anchors'][self.anchor('A', 'L1')]['ref']['quote'] = 'changed'
        with self.assertRaises(ValueError): self.inspect()

    def test_tampered_file(self):
        self.complete()
        (self.ws.root / self.ws.get('source', 'A')['object']).write_text('changed')
        with self.assertRaises(ValueError): self.inspect()

    def test_save_requires_confirmation(self):
        self.complete()
        with self.assertRaises(ValueError): save_review(self.ws, self.p, self.c, 'reviewer')

    def test_save_blocks_incomplete(self):
        with self.assertRaises(ValueError): save_review(self.ws, self.p, self.c, 'reviewer', confirmed=True)

    def test_saved_matrix_complete(self):
        rows = self.save()
        ev = self.p['anchors'][self.anchor('F', 'L2')]['ref']
        rows = [confirm_row(r, 'Synthetic answer', [ev], 'reviewer', self.ws, DATE) for r in rows]
        self.assertEqual(check_reviewed_matrix(self.ws, self.case, DATE, rows), [])

    def test_saved_matrix_omission(self):
        rows = self.save()
        with self.assertRaises(ValueError): check_reviewed_matrix(self.ws, self.case, DATE, rows[:-1])

    def test_saved_matrix_duplicate(self):
        rows = self.save()
        with self.assertRaises(ValueError): check_reviewed_matrix(self.ws, self.case, DATE, rows + rows[:1])

    def test_saved_matrix_excluded_fact(self):
        rows = self.save()
        ev = self.p['anchors'][self.anchor('G', 'L1')]['ref']
        rows[0] = confirm_row(rows[0], 'Synthetic answer', [ev], 'reviewer', self.ws, DATE)
        with self.assertRaises(ValueError): check_reviewed_matrix(self.ws, self.case, DATE, rows)

    def test_saved_matrix_foreign_case(self):
        rows = self.save()
        ev = self.ws.source_refs(['X'], DATE)[0]
        rows[0] = confirm_row(rows[0], 'Synthetic answer', [ev], 'reviewer', self.ws, DATE)
        with self.assertRaises(ValueError): check_reviewed_matrix(self.ws, self.case, DATE, rows)

    def test_product_partition(self):
        from multi_review import product_rows
        rows = self.save()
        ev = self.p['anchors'][self.anchor('F', 'L2')]['ref']
        rows = [confirm_row(r, 'Synthetic answer', [ev], 'reviewer', self.ws, DATE) for r in rows]
        plan = product_rows(self.ws, self.case, DATE, rows, 'plan')
        comment = product_rows(self.ws, self.case, DATE, rows, 'comment')
        self.assertEqual(len(plan), 1)
        self.assertEqual(len(comment), 1)
        self.assertNotEqual(plan[0]['task_id'], comment[0]['task_id'])
        with self.assertRaises(ValueError): product_rows(self.ws, self.case, DATE, rows, 'report')

    def test_product_requires_all_reviewed(self):
        from multi_review import product_rows
        rows = self.save()
        with self.assertRaises(ValueError): product_rows(self.ws, self.case, DATE, rows, 'plan')
